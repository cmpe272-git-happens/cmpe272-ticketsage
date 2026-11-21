---
id: KB-0055
title: Docker Desktop won't start
type: guide
audience: everyone
category: software
support_group: Service Desk
keywords: docker, docker desktop, docker engine stopped, containers, virtualization, wsl, developer tools
owner: Service Desk
last_reviewed: 2026-11-20
---

# Docker Desktop won't start

## Symptoms
- Docker Desktop shows "Docker Engine stopped" or keeps starting forever
- `docker` commands say they can't connect to the Docker daemon
- It stopped working after a laptop update

## Cause
Docker needs virtualization features, enough disk space and memory, and a version that
works with your operating system. Updates and full disks are the usual causes.

## Fix
1. Quit Docker Desktop fully and start it again.
2. Restart the laptop, especially after an operating system update.
3. Free up disk space. Remove old images and stopped containers with Docker's clean-up option.
4. Update Docker Desktop from the **Company Portal**. Don't install it from the internet;
   the company version includes the licence.

## Still not working?
- Submit a ticket to **Service Desk** with the error message, your laptop model and
  operating system version.

## Related
- KB-0027 Laptop running slow
- KB-0011 Installing approved software
