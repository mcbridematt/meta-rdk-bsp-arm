#!/bin/sh

set -e

# Creates a new Incus project with the following:
# - RDK-B router created from supplied image (qcow2)
# - A client container attached to the RDK-B LAN
# The router LAN network is created as "r2c-<IDX>"
# in the global namespace

if [ "$#" -lt 2 ]; then
    echo "Usage: PROJECT_INDEX IMAGE_FILE" > /dev/stderr
    exit 1
fi

incus list 1>/dev/null 2>&1 || {
    echo "ERROR: Cannot connect to incus, perhaps you need to run with sudo?" > /dev/stderr
    exit 1
}

PROJECT_INDEX=$1

IMAGE_FILE=$2
if [ ! -f "${IMAGE_FILE}" ]; then
    echo "ERROR: ${IMAGE_FILE} does not exist" > /dev/stderr
    exit 1
fi

METADATA_TEMP_DIR=$(mktemp -d)

cat <<EOF > "${METADATA_TEMP_DIR}/metadata.yaml"
architecture: arm64
creation_date: $(date +%s)
properties:
  description: RDK-B image
  os: RDK-B
  release: 20260520061518
EOF

METADATA_TGZ="${METADATA_TEMP_DIR}/metadata.tar.gz"
tar -C "${METADATA_TEMP_DIR}" \
    -zcf "${METADATA_TGZ}" \
    metadata.yaml

NEW_PROJECT_NAME="rdkb-test-${PROJECT_INDEX}"

NEW_IMAGE_NAME="rdkb-${PROJECT_INDEX}"

NEW_ROUTER_INSTANCE_NAME="rdkb-ci-test-${PROJECT_INDEX}"
NEW_TESTCLIENT_INSTANCE_NAME="testclient-${PROJECT_INDEX}"
NEW_ROUTER2CLIENT_NETWORK_NAME="r2c-${PROJECT_INDEX}"

incus project create "${NEW_PROJECT_NAME}"
echo "Created Incus project: ${NEW_PROJECT_NAME}"

incus --project="${NEW_PROJECT_NAME}" network create "${NEW_ROUTER2CLIENT_NETWORK_NAME}" dns.mode=none ipv4.address=none ipv6.address=none --type=bridge 

incus --project="${NEW_PROJECT_NAME}" image import "${METADATA_TGZ}" "${IMAGE_FILE}" --alias "${NEW_IMAGE_NAME}"

rm -rf "${METADATA_TEMP_DIR}"

incus --project="${NEW_PROJECT_NAME}" create "${NEW_IMAGE_NAME}" "${NEW_ROUTER_INSTANCE_NAME}" --vm \
  --storage default \
  -c security.secureboot=false \
  -c limits.cpu=2 \
  -c limits.memory=2GiB  \
  -n "${NEW_ROUTER2CLIENT_NETWORK_NAME}"
incus --project="${NEW_PROJECT_NAME}" network attach bng2cpe "${NEW_ROUTER_INSTANCE_NAME}" eth1
incus --project="${NEW_PROJECT_NAME}" start "${NEW_ROUTER_INSTANCE_NAME}"
incus --project="${NEW_PROJECT_NAME}" create --storage default images:alpine/3.24 "${NEW_TESTCLIENT_INSTANCE_NAME}" -n "${NEW_ROUTER2CLIENT_NETWORK_NAME}"
incus --project="${NEW_PROJECT_NAME}" start "${NEW_TESTCLIENT_INSTANCE_NAME}"
