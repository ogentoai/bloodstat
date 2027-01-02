# Run Bloodstat on a server

Bloodstat is one program that keeps everything in one folder. It needs no database, and a small machine is enough: ten questions about 10 million events take about 130 MB of memory. Funnels, retention and flags look at everybody one by one, so with very many people it needs more. With 400,000 people and 5 million events, it used 730 MB after a look at every page.

## 1. Install

```bash
curl -fsSL https://raw.githubusercontent.com/ogentoai/bloodstat/main/install.sh | sh
sudo mv bloodstat /usr/local/bin/
```

## 2. Keep it running

On Linux with systemd, give it a user and a folder of its own:

```bash
sudo useradd --system --home-dir /var/lib/bloodstat --create-home bloodstat
```

Put this in `/etc/systemd/system/bloodstat.service`:

```ini
[Service]
User=bloodstat
ExecStart=/usr/local/bin/bloodstat --data /var/lib/bloodstat --keep 365
Restart=always

[Install]
WantedBy=multi-user.target
```

Then start it, and read your key and your token:

```bash
sudo systemctl enable --now bloodstat
journalctl -u bloodstat
```

`--keep 365` forgets events, recordings and heat after a year, and source maps that no error needed for a year. They are gone from every answer at once, and from the disk when everything in their file is that old, mostly within a day. Leave it out to keep everything.

## 3. Put HTTPS in front

Bloodstat only listens to its own machine, on port 7777. With [Caddy](https://caddyserver.com), one line opens it to the world with a certificate:

```bash
caddy reverse-proxy --from stats.yourcompany.com --to localhost:7777
```

Now open `https://stats.yourcompany.com/login?key=key_…` with your key. If the program in front runs on another machine, start Bloodstat with `--public`.

## With Docker

```bash
docker build -t bloodstat https://github.com/ogentoai/bloodstat.git
docker run -d --restart always -p 127.0.0.1:7777:7777 -v bloodstat:/data bloodstat
```

## A copy in Postgres

Bloodstat needs no database. If you have a Postgres, it can [keep a copy of your events there](postgres.md).

## The token and the key

| Starts with | What it is | Where you use it |
| --- | --- | --- |
| `phc_` | The token of your app. It is public, and can only send events | `posthog.init` in your app |
| `key_` | Your key. It reads everything, so keep it secret | The dashboard, the API and your agent |

Both are on the page **Set up**. To choose the key yourself, set `BLOODSTAT_KEY`.

## The time zone

Days begin at midnight where the server is. To choose another place, start Bloodstat with the time zone in `TZ`, such as `TZ=Europe/Amsterdam`. In the file for systemd that is the line `Environment=TZ=Europe/Amsterdam`.

## Erase one person

Somebody can ask you to delete what you know about them. Stop the server first, and look at what is there. Any `distinct_id` of that person will do, such as the one that your app gives to `identify`:

```bash
sudo systemctl stop bloodstat
sudo -u bloodstat bloodstat erase ada@example.com --data /var/lib/bloodstat
```

Add `--yes` to erase it, and start the server again:

```bash
sudo -u bloodstat bloodstat erase ada@example.com --data /var/lib/bloodstat --yes
sudo systemctl start bloodstat
```

- **What goes:** their events under every id, from before and after they signed in, with their recordings, their places on heatmaps and on fixed lists, and what flags remember about them. There is no way back.
- **If it is broken off,** run it again.
- **Who comes back** with the same id is somebody new.
- **What stays:** backups of the folder, and what you typed yourself, such as a cohort with their e-mail address. The command says so if it finds one. Events of other people can also name them, for example if two people used the same browser.
- **With [a copy in Postgres](postgres.md)** it refuses, because the copy would still have everything.

## Backups and updates

- **Who can look inside:** only the user that runs it. Your key is in the data folder, so keep it that way.
- **Backup:** everything is in the data folder. Stop Bloodstat for a moment, and copy the folder. With [a copy in Postgres](postgres.md), start that again after you put a backup back.
- **Update:** run the install command again, put the new program in place of the old one, and restart it. The data stays as it is.
- **Back to an older version:** put the old program back. Version 0.2.0 doesn't know flags, cohorts, experiments and surveys, and leaves them alone. They are there again with the new version.

## More options

`bloodstat --help` shows them all.
