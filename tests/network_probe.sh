#!/bin/sh
# Test DNS and HTTPS inside a disposable Docker network. No API keys or paid requests.
set -eu
name="mb-probe-$$"
side="$name-side"
test_image="$name-test"
ids=""
cleanup() {
    for id in $ids; do docker rm -f "$id" >/dev/null 2>&1 || true; done
    docker network rm "$name" >/dev/null 2>&1 || true
    if [ -z "$prebuilt" ]; then docker image rm "$side" "$test_image" >/dev/null 2>&1 || true; fi
}
prebuilt=""
if [ "$#" -eq 2 ]; then
    prebuilt=1
    side=$1
    test_image=$2
elif [ "$#" -ne 0 ]; then
    echo "Usage: sh tests/network_probe.sh [sidecar-image probe-image]" >&2
    exit 2
fi
trap cleanup EXIT
if [ -z "$prebuilt" ]; then
    context=$(python -c 'from harbor.environments.docker.docker import DockerEnvironment as D; print(D._egress_control_sidecar_dockerfile_path().parent)')
    docker build -t "$side" "$context"
    docker build -t "$test_image" - <<'EOF'
FROM alpine:3.21
RUN apk add --no-cache openssl
EOF
fi
docker network create --internal "$name" >/dev/null
start() {
    id=$(docker run -d "$@")
    ids="$id $ids"
}
domains='api.deepseek.com judge.example.org github.com huggingface.co other.test'
start --network "$name" --network-alias api.deepseek.com --network-alias judge.example.org \
      --network-alias github.com --network-alias huggingface.co --network-alias other.test \
      "$test_image" /bin/sh -ec '
          openssl req -config /dev/null -x509 -newkey rsa:2048 -keyout /tmp/key -out /tmp/cert -nodes -subj /CN=mb-test -days 1
          exec openssl s_server -accept 443 -www -quiet -key /tmp/key -cert /tmp/cert'
server=$id
probe() {
    # All five aliases refer to the same test server with an ephemeral self-signed cert.
    docker exec "$1" /bin/sh -c '
        expected=$1
        shift
        bad=0
        for domain; do
            if timeout 6 wget --no-check-certificate -q -O /dev/null "https://$domain/"; then
                status=allow
            else
                status=deny
            fi
            echo "$domain $status"
            want=deny
            if [ "$expected" = all ] || [ "$expected" = "$domain" ]; then want=allow; fi
            [ "$status" = "$want" ] || bad=1
        done
        exit "$bad"' sh "$2" $domains
}
start --network "$name" --cap-drop NET_RAW "$test_image" /bin/sleep 1200
control=$id
echo CONTROL
sleep 2
probe "$control" all || { docker logs "$server"; exit 1; }
for role in agent judge; do
    host=api.deepseek.com
    if [ "$role" = judge ]; then host=judge.example.org; fi
    echo "$role"
    start --network "$name" --cap-add NET_ADMIN --cap-add NET_RAW \
        -e EGRESS_CONTROL_INITIAL_NETWORK_MODE=allowlist -e EGRESS_CONTROL_INITIAL_ALLOWED_HOSTS="$host" \
        --entrypoint /opt/egress-sidecar/entrypoint.sh "$side"
    filter=$id
    for i in 1 2 3 4 5 6 7 8; do
        sleep 1
        if docker exec "$filter" test -f /tmp/harbor-docker-egress-control-sidecar.ready; then break; fi
    done
    docker exec "$filter" test -f /tmp/harbor-docker-egress-control-sidecar.ready
    start --network "container:$filter" --cap-drop NET_RAW "$test_image" /bin/sleep 1200
    if [ "$role" = agent ]; then agent=$id; else judge=$id; fi
    probe "$id" "$host"
done
echo RECHECK
probe "$agent" api.deepseek.com
probe "$judge" judge.example.org
echo MOCK
start --network none "$test_image" /bin/sleep 1200
probe "$id" none
echo PASS
