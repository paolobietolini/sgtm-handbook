# Docker Compose

Runs sGTM on your own server: a tagging container, a preview container, and Caddy for TLS.

> **Starting point, not actively maintained.**
> Last checked on 2026-12-19 with sGTM image 4.10.0, Caddy 2.11.9 and Docker Compose 5.8.1.

[SPEC.md](../../SPEC.md) explains every setting. This example does the same as the others in `deploy/`.

## What you need

- A server with Docker and Docker Compose. The image is built for `linux/amd64`, so ARM servers do not work out of the box.
- Two host names, such as `sgtm.example.com` and `preview.sgtm.example.com`. Both need a DNS record that points to the server. If your DNS provider is also a CDN, such as Cloudflare, turn the proxy off for both. Otherwise sGTM sees [the address of the CDN](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#defaults) and not the address of your visitor.
- Ports 80 and 443 open to the internet. Caddy needs them to [get certificates](https://caddyserver.com/docs/automatic-https). If another Caddy already uses them, see [below](#if-you-already-run-caddy).
- The [config string](../../SPEC.md#container_config) of your server container.

## Deploy

```sh
cp .env.example .env
# Fill in .env, then start everything:
docker compose up -d
```

## If you already run Caddy

Only one program can use ports 80 and 443. If Caddy already runs in Docker on your server, let it serve sGTM too:

1. In `compose.yaml`, delete the `caddy` service and the `volumes` block at the end.
2. At the end of the file, where the `volumes` block was, [join the network of your Caddy](https://docs.docker.com/compose/how-tos/networking/#use-an-existing-external-network). `docker network ls` shows its name.

   ```yaml
   networks:
     default:
       name: caddy_default
       external: true
   ```

3. Copy the two blocks from `Caddyfile` to your own Caddyfile. Replace the variables with your host names.
4. Start sGTM with `docker compose up -d`. Then [reload your Caddy](https://caddyserver.com/docs/running#docker-compose).

The sGTM containers need no `ports`. Caddy reaches them by name inside that network.

If preview mode does not work, the containers may not reach the public address of your server. Then give your own Caddy service the `aliases` from `compose.yaml`, with your preview host name.

If your Caddy runs outside Docker, skip step 2. [Publish a port on `127.0.0.1`](https://docs.docker.com/engine/network/port-publishing/#publishing-ports) for each service instead, such as `127.0.0.1:8081:8080`. Use that address in your Caddyfile.

## Check

```sh
docker compose ps
curl -i https://sgtm.example.com/healthy
curl -i https://preview.sgtm.example.com/healthy
```

Both calls must return status 200 and `ok`.
Then [test preview mode](../../SPEC.md#how-to-check-a-deployment).

If a container keeps restarting, read its log with `docker compose logs server-side-tagging`.

- `Failed to decode the container config`: the config string is incomplete or has extra characters.
- `Fetching container from ... failed`: the config string is wrong, or the server cannot reach `www.googletagmanager.com`.

## Update the image

1. Change the version in `compose.yaml`. One line covers both services.
2. Commit the change.
3. Run `docker compose up -d`.

Tagging is down while the new container starts.

## Keep it running

- **Health.** Docker marks a container that fails its check as `unhealthy`, but does not restart it. Watch for that in `docker compose ps`.
- **Restarts.** Google asks you to [restart the servers periodically](https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#best_practices_2). Run `docker compose restart server-side-tagging server-side-tagging-preview`, for example from a cron job.
- **One server.** If it goes down, tagging stops. Google recommends at least two tagging instances. More containers on the same server do not protect you from that.

## Remove

```sh
docker compose down
```

Add `--volumes` to also delete the certificates.
