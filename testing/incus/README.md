# Incus based testing framework

## What is Incus, and why are we using it?

[Incus](https://linuxcontainers.org/incus/) is a project from the Linux Containers community
which allows containers and virtual machines to be managed and connected in the same stack.

The management style of Incus is similar to container tools like docker and podman.

For us, the ability to run a virtual machine along side containers is compelling, as it
gives us a way to spin up a RDK-B virtual machine together with a light container test client
and upstream services.

We intend to extend the same stack in the future to "bare metal", however, some details
still need to be worked out. 

However, If your Incus system has multiple Ethernet controllers, you can easily bridge
one of the emulated resources (such as our mock BNG) to a physical router.

## What does this stack provide?

* A simulated "BNG" providing IPv4 and IPv6 connectivity

* A User Services Platform (USP) controller using the [RDK reference controller](https://github.com/rdkcentral/rdkb-usp-reference-controller/)

* An automated test suite using python's `unittest` module

## Requirements

* Currently, our Incus setup is only tested on a native **64-bit Arm host** with **virtualization capability**. Support for emulation under x86-64 is being studied.

   Ideally, your Arm64 Incus host will have access to plenty of RAM (8GiB or more) and fast
   NVMe/SSD storage.

* Incus can be run on many Linux distributions. See the [Installation guide](https://linuxcontainers.org/incus/docs/main/tutorial/first_steps/) on `linuxcontainers.org` for more information.

All instructions in this document have been tested with Incus 7.0.

To setup the mock/test BNG and USP controller, outbound internet access is required.

# Setup instructions

## Initial system setup / Install+Configure Incus

Please refer to the **[first steps](https://linuxcontainers.org/incus/docs/main/tutorial/first_steps/)** on the `linuxcontainers.org` website.

For the purposes of our use case, you can run `sudo incus admin init` and accept the
default answers to the questions it asks:

```
debian@debianincus:~$ sudo incus admin init
Would you like to use clustering? (yes/no) [default=no]:
Do you want to configure a new storage pool? (yes/no) [default=yes]:
Name of the new storage pool [default=default]:
Name of the storage backend to use (dir, truenas) [default=dir]:
Where should this storage pool store its data? [default=/var/lib/incus/storage-pools/default]:
Would you like to create a new local network bridge? (yes/no) [default=yes]:
What should the new bridge be called? [default=incusbr0]:
What IPv4 address should be used? (CIDR subnet notation, “auto” or “none”) [default=auto]:
What IPv6 address should be used? (CIDR subnet notation, “auto” or “none”) [default=auto]:
Would you like the server to be available over the network? (yes/no) [default=no]: yes
Address to bind to (not including port) [default=all]:
Port to bind to [default=8443]:
Would you like stale cached images to be updated automatically? (yes/no) [default=yes]: yes
Would you like a YAML "init" preseed to be printed? (yes/no) [default=no]:


```

## Authenticating with the Incus daemon

By default, the `incus` command line tool will interact with the Incus daemon on the
local system using a unix domain socket (`/var/lib/incus/unix.socket`), which, by default,
only the `root` user will have access to.

Like other tools you may be familiar with, you can configure Incus to allow access over
a network and/or to allow non-root users to access it.

We have prefixed `sudo` before commands below to signal that you need access to the Incus
server to be able to run the commands.

An easy way to check if you have the right access to Incus, or not, is to run `incus version`.
If you have access to the Incus daemon, it will be able to read the server version.

```
# As a non-root user without access to the Incus socket
debian@incushost$ incus version
Client version: 7.7
Server version: unreachable
# As root
debian@incushost$ sudo incus version
Client version: 7.7
Server version: 7.7
```

For more information, see the offical [Incus security documentation](https://linuxcontainers.org/incus/docs/main/explanation/security/#security-daemon-access) on `linuxcontainers.org`.

## Setup virtual BNG

```
sudo ./setup-bng.sh

sudo incus list
┌──────────────┬─────────┬───────────────────────┬────────────────────────────────────────────────┬─────────────────┬───────────┐
│     NAME     │  STATE  │         IPV4          │                      IPV6                      │      TYPE       │ SNAPSHOTS │
├──────────────┼─────────┼───────────────────────┼────────────────────────────────────────────────┼─────────────────┼───────────┤
│ alpinerouter │ RUNNING │ 100.64.65.1 (eth1)    │ fd42:8bfc:dc88:9a71:1266:6aff:feb7:5021 (eth0) │ VIRTUAL-MACHINE │ 0         │
│              │         │ 10.127.149.173 (eth0) │ 3ff0::1 (eth1)                                 │                 │           │
└──────────────┴─────────┴───────────────────────┴────────────────────────────────────────────────┴─────────────────┴───────────┘
```

### Test BNG / Connect a test container

A client container connected to the `bng2cpe` network should acqurie an IPv4 address from our
CG-NAT range, and a test prefix (`3ff0::`) IPv6 address.

```
sudo incus create images:alpine/3.24 client --network bng2cpe
sudo incus start client
debian@debianincus:~/incus$ sudo incus list
┌──────────────┬─────────┬───────────────────────┬────────────────────────────────────────────────┬─────────────────┬───────────┐
│     NAME     │  STATE  │         IPV4          │                      IPV6                      │      TYPE       │ SNAPSHOTS │
├──────────────┼─────────┼───────────────────────┼────────────────────────────────────────────────┼─────────────────┼───────────┤
│ alpinerouter │ RUNNING │ 100.64.65.1 (eth1)    │ fd42:8bfc:dc88:9a71:1266:6aff:feb7:5021 (eth0) │ VIRTUAL-MACHINE │ 0         │
│              │         │ 10.127.149.173 (eth0) │ 3ff0::1 (eth1)                                 │                 │           │
├──────────────┼─────────┼───────────────────────┼────────────────────────────────────────────────┼─────────────────┼───────────┤
│ client       │ RUNNING │ 100.64.65.10 (eth0)   │ 3ff0::1266:6aff:fe6e:dc5c (eth0)               │ CONTAINER       │ 0         │
└──────────────┴─────────┴───────────────────────┴────────────────────────────────────────────────┴─────────────────┴───────────┘
```

## Setup the USP controller

(TODO)

# Testing an RDK-B Image

## Importing an RDK-B image

Importing an image will create an Incus project in the format of `rdkb-test-<IDX>`, where `IDX`
is a number (for example: a CI pipeline identifier).

```
sudo ./import_image.sh 1234 rdk-generic-broadband-image-armefi64-rdk-broadband.wic.qcow2

Project rdkb-test-1234 created
Created Incus project: rdkb-test-1234
Network r2c-1234 created
Image imported with fingerprint: f0f9b29a737fcd6a57ccdcf5448eb996f3747d4d754c55a2688f30f2f75f9a25
Creating rdkb-ci-test-1234
Creating testclient-1234

```

If you run `incus --project=rdkb-test-1234 list`, you will get a list of resources in the project:

```
sudo incus --project=rdkb-test-1234 list
┌───────────────────┬─────────┬───────────────────────┬─────────────────────────────────────────┬─────────────────┬───────────┐
│       NAME        │  STATE  │         IPV4          │                  IPV6                   │      TYPE       │ SNAPSHOTS │
├───────────────────┼─────────┼───────────────────────┼─────────────────────────────────────────┼─────────────────┼───────────┤
│ rdkb-ci-test-1234 │ RUNNING │ 192.168.245.1 (br403) │ 3ff0::2 (eth1)                          │ VIRTUAL-MACHINE │ 0         │
│                   │         │ 192.168.106.1 (br106) │ 3ff0:4000::1266:6aff:fee5:c2f5 (brlan0) │                 │           │
│                   │         │ 100.64.65.11 (eth1)   │                                         │                 │           │
│                   │         │ 10.0.0.1 (brlan0)     │                                         │                 │           │
├───────────────────┼─────────┼───────────────────────┼─────────────────────────────────────────┼─────────────────┼───────────┤
│ testclient-1234   │ RUNNING │ 10.0.0.227 (eth0)     │ 3ff0:4000::1266:6aff:fe76:f8ef (eth0)   │ CONTAINER       │ 0         │
└───────────────────┴─────────┴───────────────────────┴─────────────────────────────────────────┴─────────────────┴───────────┘
```

Additionally, a bridge network is created in the Incus top level, named `r2c-IDX` (`r2c` stands for "Router 2 Client"). This is the connection between the router `rdkb-ci-test-1234` and client (`testclient-1234`).
```
$ sudo incus network list r2c-1234
┌──────────┬────────┬─────────┬──────┬──────┬─────────────┬─────────┬─────────┐
│   NAME   │  TYPE  │ MANAGED │ IPV4 │ IPV6 │ DESCRIPTION │ USED BY │  STATE  │
├──────────┼────────┼─────────┼──────┼──────┼─────────────┼─────────┼─────────┤
│ r2c-1234 │ bridge │ YES     │ none │ none │             │ 2       │ CREATED │
└──────────┴────────┴─────────┴──────┴──────┴─────────────┴─────────┴─────────┘
$ sudo incus network show r2c-1234
config:
  dns.mode: none
  ipv4.address: none
  ipv6.address: none
description: ""
name: r2c-1234
type: bridge
used_by:
  - /1.0/instances/rdkb-ci-test-1234?project=rdkb-test-1234
  - /1.0/instances/testclient-1234?project=rdkb-test-1234
managed: true
status: Created
locations:
  - none
project: default
```

## Interacting with the RDK-B image

When a `meta-rdk-bsp-arm` image is run under Incus, the Incus Agent will be installed automatically.

The Incus agent allows us to interact with the RDK-B VM without having to open a VNC console.

Use `incus --project=rdkb-test-IDX exec rdkb-ci-test-IDX -- sh -l` to get a command line inside
the RDK-B VM:

```
$ sudo incus --project=rdkb-test-1234 exec rdkb-ci-test-1234 -- sh -l
root@rdkb-arm:~# uname -a
Linux rdkb-arm 6.18.54-yocto-standard-00270-g09f79f701782 #1 SMP Sun Oct  4 03:54:26 UTC 2026 aarch64 GNU/Linux
root@rdkb-arm:~# cat /etc/os-release 
ID=rdk
NAME=RDK (A Yocto Project based Distro)
VERSION=6.1 (kirkstone)
VERSION_ID=6.1
PRETTY_NAME=RDK (A Yocto Project based Distro) 6.1 (kirkstone)
root@rdkb-arm:~# cat /version.txt 
imagename:rdk-generic-broadband-image-armefi64-rdk-broadband-20261130045642
BRANCH=rdk-next
YOCTO_VERSION=kirkstone
VERSION=6.1.11.30.26
SPIN=0
BUILD_TIME="2026-11-30 04:56:42"
JENKINS_JOB=Default
JENKINS_BUILD_NUMBER=0
Generated on Mon Nov 30  04:56:42 UTC 2026
root@rdkb-arm:~#
```

The agent can also be used to copy files to (`push`) and from (`pull`) the RDK-B VM:

Copy/pull from an instance:
```
incus --project=rdkb-test-IDX file pull rdkb-ci-test-IDX/<PATH_INSIDE_INSTANCE> <DESTINATION_ON_HOST>
```

Copy/push to an instance:
```
incus --project=rdkb-test-IDX file push <FILE_ON_HOST> rdkb-ci-test-IDX/<PATH_INSIDE_INSTANCE>
```

For example, to copy the `version.txt` from the RDK-B router VM into your working directory:

```
debian@incushost$ sudo incus --project=rdkb-test-1234 file pull rdkb-ci-test-1234/version.txt .
debian@incushost$ cat version.txt 
imagename:rdk-generic-broadband-image-armefi64-rdk-broadband-20261130045642
BRANCH=rdk-next
YOCTO_VERSION=kirkstone
VERSION=6.1.11.30.26
SPIN=0
BUILD_TIME="2026-11-30 04:56:42"
JENKINS_JOB=Default
JENKINS_BUILD_NUMBER=0
Generated on Mon Nov 30  04:56:42 UTC 2026
```

## Running the unit tests

`testsuite.py` contains a suite of tests from both the router and client point of view.

To launch them:

```
python3 testsuite.py <PROJECT_NAME>
```

For example:

```
python3 testsuite.py rdkb-test-1234
Using project: rdkb-test-1234
Using router: rdkb-ci-test-1234
Using test client: testclient-1234
test_01_router_boots (__main__.RouterNetworkTests.test_01_router_boots) ... 
OS information:
fqdn='localhost' hostname='rdkb-arm' kernel_version='6.18.54-yocto-standard-00270-g09f79f701782' os='RDK (A Yocto Project based Distro)' os_version='6.1'

version.txt data: 
----------------------------------------------
imagename:rdk-generic-broadband-image-armefi64-rdk-broadband-20261130045642
BRANCH=rdk-next
YOCTO_VERSION=kirkstone
VERSION=6.1.11.30.26
SPIN=0
BUILD_TIME="2026-11-30 04:56:42"
JENKINS_JOB=Default
JENKINS_BUILD_NUMBER=0
Generated on Mon Nov 30  04:56:42 UTC 2026

----------------------------------------------
ok
test_02_router_has_wan_ipv4_and_ipv6 (__main__.RouterNetworkTests.test_02_router_has_wan_ipv4_and_ipv6) ... Router WAN IPv4 from TR-181: 100.64.65.11
WAN interface identified as: eth1
Router WAN IPv6: 3ff0::2
ok
test_03_router_brlan0_has_ipv4_and_ipv6 (__main__.RouterNetworkTests.test_03_router_brlan0_has_ipv4_and_ipv6) ... Router LAN IPv4: 10.0.0.1
Router LAN IPv6: 3ff0:4000::1266:6aff:fee5:c2f5
ok
test_04_client_gets_addresses_and_reaches_router (__main__.RouterNetworkTests.test_04_client_gets_addresses_and_reaches_router) ... Test client IPv4: 10.0.0.227
Test client IPv6: 3ff0:4000::1266:6aff:fe76:f8ef
ok

----------------------------------------------------------------------
Ran 4 tests in 2.046s

OK
```

# Removal/teardown of test environment

To remove the instances created by `import_image.sh`, you need to delete the
Incus project holding the router and client, as well as the network between them.

Forcibly removing the project will automatically delete the router VM and client container:

```
(pyincusd-venv) root@debianincus:/home/debian/incus# incus project list
┌───────────────────┬────────┬──────────┬─────────────────┬─────────────────┬──────────┬───────────────┬───────────────────────┬─────────┐
│       NAME        │ IMAGES │ PROFILES │ STORAGE VOLUMES │ STORAGE BUCKETS │ NETWORKS │ NETWORK ZONES │      DESCRIPTION      │ USED BY │
├───────────────────┼────────┼──────────┼─────────────────┼─────────────────┼──────────┼───────────────┼───────────────────────┼─────────┤
│ default (current) │ YES    │ YES      │ YES             │ YES             │ YES      │ YES           │ Default Incus project │ 12      │
├───────────────────┼────────┼──────────┼─────────────────┼─────────────────┼──────────┼───────────────┼───────────────────────┼─────────┤
│ rdkb-test-1234    │ YES    │ YES      │ YES             │ YES             │ NO       │ NO            │                       │ 5       │
└───────────────────┴────────┴──────────┴─────────────────┴─────────────────┴──────────┴───────────────┴───────────────────────┴─────────┘
(pyincusd-venv) root@debianincus:/home/debian/incus# incus project rm -f rdkb-test-1234
Remove rdkb-test-1234 and everything it contains (instances, images, volumes, networks, ...) (yes/no): yes
Project rdkb-test-1234 deleted
(pyincusd-venv) root@debianincus:/home/debian/incus# incus project list
┌───────────────────┬────────┬──────────┬─────────────────┬─────────────────┬──────────┬───────────────┬───────────────────────┬─────────┐
│       NAME        │ IMAGES │ PROFILES │ STORAGE VOLUMES │ STORAGE BUCKETS │ NETWORKS │ NETWORK ZONES │      DESCRIPTION      │ USED BY │
├───────────────────┼────────┼──────────┼─────────────────┼─────────────────┼──────────┼───────────────┼───────────────────────┼─────────┤
│ default (current) │ YES    │ YES      │ YES             │ YES             │ YES      │ YES           │ Default Incus project │ 12      │
└───────────────────┴────────┴──────────┴─────────────────┴─────────────────┴──────────┴───────────────┴───────────────────────┴─────────┘
(pyincusd-venv) root@debianincus:/home/debian/incus# 
```

Then, remove the router to client network:

```
incus network list r2c-1234
┌──────────┬────────┬─────────┬──────┬──────┬─────────────┬─────────┬─────────┐
│   NAME   │  TYPE  │ MANAGED │ IPV4 │ IPV6 │ DESCRIPTION │ USED BY │  STATE  │
├──────────┼────────┼─────────┼──────┼──────┼─────────────┼─────────┼─────────┤
│ r2c-1234 │ bridge │ YES     │ none │ none │             │ 0       │ CREATED │
└──────────┴────────┴─────────┴──────┴──────┴─────────────┴─────────┴─────────┘
(pyincusd-venv) root@debianincus:/home/debian/incus# sudo incus network rm r2c-1234
Network r2c-1234 deleted
```
