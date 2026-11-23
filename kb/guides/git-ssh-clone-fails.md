---
id: KB-0054
title: Git clone or push fails
type: guide
audience: everyone
category: software
support_group: Service Desk
keywords: git, github, clone failed, push rejected, permission denied publickey, ssh key, repository not found, developer
owner: Service Desk
last_reviewed: 2026-11-20
---

# Git clone or push fails

## Symptoms
- `Permission denied (publickey)` when cloning or pushing
- "Repository not found" for a repository your team uses
- Push is rejected even though clone works

## Cause
Git needs an SSH key or token registered to your work account, and access to the
repository through your team. "Not found" often means you don't have access yet.

## Fix
1. Create an SSH key on your laptop if you don't have one, and add the **public** key to
   your account settings on the company Git server. Never share the private key.
2. Check you're signed in to the Git server with your **work** account, not a personal one.
3. Ask the repository owner or team lead to add you to the team that owns the repository.
4. If push is rejected on a protected branch, push to a new branch and open a pull request.

## Still not working?
- Submit a ticket to **Service Desk** with the repository name and the exact error.

## Related
- KB-0011 Installing approved software
- KB-0016 Software and SaaS access approval
