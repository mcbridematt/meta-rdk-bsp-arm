#!/bin/sh
apk add --no-cache kea radvd nftables-openrc nftables kea-hook-run-script sudo
echo "auto eth1" >> /etc/network/interfaces
printf "iface eth1\n\taddress 100.64.65.1/24\n" >> /etc/network/interfaces
printf "\taddress 3ff0::0:1/64\n" >> /etc/network/interfaces
cat <<'EOF' > /tmp/configfiles.b64
## INSERT CONFIG BLOB HERE
EOF
base64 -d /tmp/configfiles.b64 > /tmp/configfiles.tar.gz
tar -C / -zxvf /tmp/configfiles.tar.gz
rc-update add kea-dhcp4 default
rc-update add kea-dhcp6 default
rc-update add radvd default
rc-update add nftables default
/etc/init.d/networking restart
/etc/init.d/kea-dhcp4 start
/etc/init.d/kea-dhcp6 start
/etc/init.d/radvd start
ln -s /usr/share/nftables/ipv4-nat.nft /etc/nftables.d/0001-ipv4-nat.nft
/etc/init.d/nftables start
/etc/init.d/sysctl restart
chmod +x /usr/share/kea/scripts/ip6-lease-handler.sh
chmod 0644 /etc/sudoers.d/kea
