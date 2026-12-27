<div align="center">

![Square Bot](./assets/banner.svg)

[![Pycord](https://shieldcn.dev/badge/Pycord-v2.8.1.svg?color=5865f2&logo=python)](https://pycord.dev)
[![SonoLink](https://shieldcn.dev/badge/SonoLink-v1.4.1.svg?color=275c96&logo=lu:AudioWaveform)](https://github.com/sonolink/sonolink)
[![Litestar](https://shieldcn.dev/badge/Litestar-v2.25.0.svg?color=edb641&logo=lu:Star&logoColor=202235&labelTextColor=202235&valueColor=202235)](https://litestar.dev)
[![SvelteKit](https://shieldcn.dev/badge/SvelteKit-v3.4.0.svg?brand=svelte)](https://svelte.dev/docs/kit)

[![Runs on Linux](https://shieldcn.dev/badge/Runs%20on-Linux-FCC624.svg?logo=linux&logoColor=000)](https://kernel.org)
[![Release](https://shieldcn.dev/github/release/swayam25/Square-Bot.svg)](https://github.com/swayam25/Square-Bot/releases/latest)
[![License](https://shieldcn.dev/github/license/swayam25/Square-Bot.svg?variant=ghost)](./LICENSE)

</div>

## 📦 Prerequisites

[![Docker](https://shieldcn.dev/badge/Docker-v23%2B.svg?brand=docker)](https://docs.docker.com/engine/install/)
[![Just](https://shieldcn.dev/badge/Just-v1.23%2B.svg?logo=lu:SquareTerminal&variant=secondary)](https://just.systems/man/en/packages.html)

## 🚀 Production

1. Clone the repository
    ```sh
    git clone https://github.com/swayam25/Square-Bot square
    cd square
    ```

2. Create `.env`, then fill in the empty keys and set `DASHBOARD_URL`
    ```sh
    just init
    ```

> [!TIP]
> Check the [configuration](#-configuration) section for details on the configuration keys.

3. Build the images and start the stack
    ```sh
    just up
    ```

4. Point your reverse proxy at the services in [reverse proxy](#-reverse-proxy). `just up` creates the `edge` network if it doesn't exist yet, and `just down` stops everything.

## 🌐 Reverse proxy

Square publishes no ports. The services a browser needs join the `edge` Docker network, and your reverse proxy gives each one a hostname and handles TLS.

| Container        | Port   | What it is                                                                             | Who should reach it | Its own login                     |
| ---------------- | ------ | -------------------------------------------------------------------------------------- | ------------------- | --------------------------------- |
| `square-caddy`   | `80`   | The dashboard                                                                          | Everyone            | Discord                           |
| `square-gateway` | `4983` | [Drizzle Gateway](https://gateway.drizzle.team), a browser and editor for the database | Admins, behind SSO  | None                              |
| `square-storage` | `9001` | [RustFS](https://rustfs.com) console, a browser for stored files                       | Admins, behind SSO  | The storage access and secret key |

Route nothing else. Postgres and Redis stay on the stack's private network, and RustFS's S3 API on `9000` is only for the bot. The bot joins `edge` only to reach a Lavalink node on the same host, so never route its API on `8080`.

> [!WARNING]
> Drizzle Gateway has no login of its own, so anyone who finds its hostname can read and change every table. The RustFS console signs in with the storage keys from `compose.prod.yaml`, which default to `square` / `youcannotpass`. Put both behind SSO.

Any proxy that can put a login in front of a hostname works, for example:

- [Pangolin](https://docs.pangolin.net/manage/resources/understanding-resources), a tunneled reverse proxy with sign-in built into each resource.
- [Traefik](https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/forwardauth/) or [Caddy](https://caddyserver.com/docs/caddyfile/directives/forward_auth) with forward auth, backed by an identity provider such as [Authelia](https://www.authelia.com/integration/proxies/introduction/) or [authentik](https://docs.goauthentik.io/add-secure-apps/providers/proxy).

## 🧭 How it fits together

[![How it fits together](./assets/diagrams/architecture.svg)](./assets/diagrams/architecture.svg)

## 🪇 Setup Lavalink

The bot needs a [Lavalink](https://github.com/lavalink-devs/Lavalink) node to play music. Set it with the `LAVALINK_` keys in `.env`.

### [Option 1] Use a free public node

There's a [community-maintained list](https://lavalink.darrennathanael.com) of free public Lavalink nodes. Pick one and put its host, port and password into `.env`.

> [!WARNING]
> Public nodes are shared with everyone else using that list. Expect rate limits, downtime, and credentials that rotate or die without notice.
>
> Fine for a quick test, not something to rely on for production.

### [Option 2] Self-host your own node (*recommended*)

Running your own node gives you full control over performance, uptime, and audio sources. See the [Lavalink docs](https://lavalink.dev) for setup.

> [!NOTE]
> Lavalink is a separate service. It isn't bundled in this repo's compose files. Run it on its own (same host or elsewhere) and point the `LAVALINK_` keys at it. On the same host, put it on the `edge` network and use its container name as `LAVALINK_HOST`.

> [!WARNING]
> It's best to host Lavalink on a **different VPS** than the one running the bot itself. Most big-name cloud providers (AWS, GCP, Azure, DigitalOcean, etc.) have their IP ranges rate-limited or blocked by YouTube, so playback breaks even though the node itself is perfectly healthy. A smaller, less popular host tends to dodge this.

## 🔑 Configuration

The bot, the dashboard and the compose files all read one `.env` at the root of the repository. Put values that contain `$` or `#` in single quotes.

| Key                     | Description                                                                                                                                     |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `OWNER_ID`              | The Discord ID of the bot owner.                                                                                                                |
| `OWNER_GUILD_IDS`       | The Discord IDs of the owner's servers, separated by commas. Owner-only commands are created only there.                                        |
| `SYSTEM_CHANNEL_ID`     | The Discord ID of the channel for startup, server join/leave and other messages.                                                                |
| `DASHBOARD_URL`         | The dashboard's public address. Links in Discord point here.                                                                                    |
| `BOT_TOKEN`             | The bot token from the Developer Portal.                                                                                                        |
| `DISCORD_CLIENT_ID`     | The application ID from the Developer Portal, the same app as `BOT_TOKEN`. Under **OAuth2**, add `<DASHBOARD_URL>/auth/callback` as a redirect. |
| `DISCORD_CLIENT_SECRET` | The OAuth2 client secret from the Developer Portal, under **OAuth2**.                                                                           |
| `BOT_API_SECRET`        | Lets only the dashboard call the bot's API. At least 32 characters.                                                                             |
| `LAVALINK_HOST`         | The host of the Lavalink server.                                                                                                                |
| `LAVALINK_PORT`         | The port of the Lavalink server. Defaults to `2333`.                                                                                            |
| `LAVALINK_PASSWORD`     | The password of the Lavalink server.                                                                                                            |
| `LAVALINK_SECURE`       | `true` to connect to Lavalink over TLS. Defaults to `false`.                                                                                    |

These are optional:

| Key                  | Default              | Description                                                            |
| -------------------- | -------------------- | ---------------------------------------------------------------------- |
| `LOG_LEVEL`          | `INFO`               | `DEBUG`, `INFO`, `WARNING` or `ERROR`. `just dev` always uses `DEBUG`. |
| `LOG_FILE`           | `false`              | Also write logs to `.cache/logs/square.log`, rotated at 5 × 5 MB.      |
| `COLOR_THEME`        | `'#1FCEEC'`          | The accent color of the bot's messages.                                |
| `COLOR_GREEN`        | `'#2ECC71'`          | The color for success.                                                 |
| `COLOR_RED`          | `'#E74C3C'`          | The color for errors.                                                  |
| `COLOR_ORANGE`       | `'#E67E22'`          | The color for warnings.                                                |
| `API_DOCS`           | `false`              | Serves the bot's API docs at `/docs`. Keep it off in production.       |
| `DATABASE_URL`       | The bundled Postgres | Another database, as `asyncpg://user:password@host:5432/name`.         |
| `STORAGE_ENDPOINT`   | The bundled RustFS   | The URL of another S3-compatible storage.                              |
| `STORAGE_BUCKET`     | `square`             | The bucket's name. The bot creates it on startup if it's missing.      |
| `STORAGE_ACCESS_KEY` | `square`             | The access key, the same as `RUSTFS_ACCESS_KEY` in the compose files.  |
| `STORAGE_SECRET_KEY` | `youcannotpass`      | The secret key, the same as `RUSTFS_SECRET_KEY` in the compose files.  |
| `STORAGE_REGION`     |                      | The bucket's region. RustFS doesn't need one.                          |

## ✨ Custom Emojis

The bot ships with a default set of Unicode emojis defined on the `Emoji` class in [`emoji.py`](./apps/bot/src/square/utils/emoji.py). You can override any of these with your own Discord custom emojis.

**How it works:** every emoji is keyed by an attribute name on the `Emoji` class (*e.g. `success`, `error`, `loading`*). The bot loads overrides from `.cache/emoji.json`, matching each entry to an attribute by name. Any attribute without an override simply falls back to its default.

There are two ways to provide overrides: sync the bundled emojis, or write `.cache/emoji.json` by hand.

### [Option 1] Sync [`apps/bot/assets/emojis`](./apps/bot/assets/emojis) (*recommended*)

The bot's emojis live in [`apps/bot/assets/emojis`](./apps/bot/assets/emojis) as full-resolution `.png`/`.gif` files, one per attribute (*e.g. `success.png` → the `success` attribute*).

Run **`/emoji`** to open a panel that compares the folder with the bot's app emojis: what's new, edited or removed, and any attribute without a file. **Sync** makes the app emojis match:
- New files are uploaded and edited files are re-uploaded. Unchanged ones are left alone, so their IDs stay the same.
- App emojis with no file are deleted.
- `.cache/emoji.json` is rewritten, and the new emojis show up without a restart.

To change an emoji, replace its file in `apps/bot/assets/emojis`, then run `/emoji` and press **Sync**. To use your own set, swap in your own files with the same names.

> [!NOTE]
> Discord takes `.png`/`.gif` files up to 256 KB, named with 2-32 letters, digits or underscores. The panel lists files that break these rules and leaves them out of the sync.

[![Emoji sync](./assets/diagrams/emojis.svg)](./assets/diagrams/emojis.svg)

### [Option 2] Write `.cache/emoji.json` manually

If your emojis are already on Discord, you can skip syncing and create `.cache/emoji.json` yourself:

```json
{
    "emoji_name": "<a:dc_emoji_name:dc_emoji_id>",
    "emoji_name": "<:dc_emoji_name:dc_emoji_id>"
}
```

| Field                | Meaning                                                           |
| -------------------- | ----------------------------------------------------------------- |
| `emoji_name`         | The attribute name on the `Emoji` class this override maps to.    |
| `<a:...>` / `<:...>` | `<a:...>` is an **animated** emoji, `<:...>` is a **static** one. |
| `dc_emoji_name`      | The emoji's name as it appears in Discord.                        |
| `dc_emoji_id`        | The emoji's unique Discord ID.                                    |

## ❤️ Contributing

Contributions are welcome! See [CONTRIBUTING.md](./CONTRIBUTING.md) for how to get a local copy running and what we look for in a pull request.
