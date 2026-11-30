#!/bin/sh
set -e
(incus network list 1>/dev/null 2>&1) || {
	echo "ERROR: You do not have access to the Incus daemon"
	echo "Perhaps you need to run this command via sudo?"
	exit 1
}
(incus config show alpinerouter 1>/dev/null 2>&1) && {
	echo "ERROR: You already have a mock BNG set up"
	echo "Remove the alpinerouter VM from Incus before running this script again"
	exit 1
}
ALPINE_IMAGE="images:alpine/3.24/tinycloud"
tar -C configfiles -zcvf - . | base64 > configfiles.tgz.b64
awk '
	/## INSERT CONFIG BLOB HERE/ {
		system("cat configfiles.tgz.b64")
		next
	}
	{ print }
' alpinerouter-user-init-template.sh > alpinerouter-user-init.sh 
rm configfiles.tgz.b64

(incus network show bng2cpe 1>/dev/null 2>&1) || {
incus network create bng2cpe --type=bridge ipv4.address=none ipv6.address=none
}
incus create "${ALPINE_IMAGE}" --vm alpinerouter 
# Ideally we would use tiny-cloud, but there appear (as of 2026-11)
# to be issues with Incus that prevent it from woring
#incus config set alpinerouter user.user-data=- < alpinerouter-user-init.sh
incus config set alpinerouter security.secureboot=false
#incus config device add alpinerouter cloud-init disk source=cloud-init:config
incus network attach bng2cpe alpinerouter eth1 eth1
incus start alpinerouter
# Workaround for tiny-cloud not working
# (Wait for incus agent to come up and push the file in there)
until incus exec alpinerouter -- true 2>/dev/null; do sleep 1; done
incus file push alpinerouter-user-init.sh alpinerouter/tmp
incus exec alpinerouter -- sh -c "/tmp/alpinerouter-user-init.sh"
# For rebuld
# incus stop alpinerouter && incus rebuild images:alpine/3.23/tinycloud alpinerouter && incus start alpinerouter

