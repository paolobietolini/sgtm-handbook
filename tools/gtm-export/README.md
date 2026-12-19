# gtm-export

Exports a Tag Manager workspace to files, so that git can show what changed.

It writes one JSON file for each tag, trigger, variable, client, template and transformation.
It works with server and web containers. Web containers have no clients and no transformations, so it skips them there.
It has read-only access. It never changes anything in Tag Manager.

> **Starting point, not actively maintained.**
> Last checked on 2026-12-19 with Python 3.12.
> It exported a small real server container with the service account login described here. The container had one item of each type.
> It also exported a small real web container with a tag, a trigger and two templates.

## What you need

- A server or web container in Tag Manager.
- Python 3.10 or newer.
- The [gcloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk).
- A Google Cloud project.
- The administrator role in your Tag Manager account, to give the export access.

## Set up access

The export reads Tag Manager as a service account with read access.
You log in as yourself, and Google lets you [act as the service account](https://docs.cloud.google.com/docs/authentication/use-service-account-impersonation).
So there is no key file that can leak.

1. Enable the two APIs and create the service account.

   ```sh
   gcloud services enable tagmanager.googleapis.com iamcredentials.googleapis.com \
     --project your-project-id
   gcloud iam service-accounts create gtm-export --project your-project-id
   ```

2. Allow yourself to act as the service account.

   ```sh
   gcloud iam service-accounts add-iam-policy-binding \
     gtm-export@your-project-id.iam.gserviceaccount.com \
     --member user:you@example.com \
     --role roles/iam.serviceAccountTokenCreator \
     --project your-project-id
   ```

3. In Tag Manager, [add the service account to the container](https://support.google.com/tagmanager/answer/6107011#add_users_to_container).
   Use its email address and the **Read** permission.

   If Tag Manager marks the address red, add it [with the API](https://developers.google.com/tag-platform/tag-manager/api/reference/rest/v2/accounts.user_permissions/create) instead.
   You can do that on the linked page, under **Try it!**. Set `parent` to `accounts/123` and use this request body:

   ```json
   {
     "emailAddress": "gtm-export@your-project-id.iam.gserviceaccount.com",
     "accountAccess": { "permission": "user" },
     "containerAccess": [{ "containerId": "456", "permission": "read" }]
   }
   ```

4. Log in. This replaces an earlier application default login on your computer.

   ```sh
   gcloud auth application-default login \
     --impersonate-service-account gtm-export@your-project-id.iam.gserviceaccount.com
   ```

## Export

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python gtm_export.py accounts/123/containers/456
```

Open the container in Tag Manager to find both numbers.
They are [in the address bar](https://developers.google.com/tag-platform/tag-manager/api/v2/devguide#get-container) of your browser.

| Option | Meaning | Default |
|---|---|---|
| `--workspace` | The name of the workspace | `Default Workspace` |
| `--output` | The folder for the files | `export` |

An export takes about half a minute, because Google allows [one request every 4 seconds](https://developers.google.com/tag-platform/tag-manager/api/v2/limits-quotas).
If a request fails, the files on your disk stay as they are.

## What you get

```
export/
  clients/1.json
  tags/12.json
  templates/3.json
  templates/3.tpl
  transformations/5.json
  triggers/9.json
  variables/4.json
```

- The file name is the ID in Tag Manager. If you rename a tag, you see one changed line, not a new file.
- The keys are sorted. Four fields are left out, because they change without telling you anything: `fingerprint`, `path`, `tagManagerUrl` and `workspaceId`.
- The code of a template is in its own `.tpl` file. In JSON, it would be a single long line.
- If you delete something in Tag Manager, the next export deletes its file.

## See what changed

Export again, then compare with your last commit.

```sh
git add export
git diff --staged
```

This repository ignores the `export` folder. Copy the tool to your own private repository to keep your exports there.

## Good to know

- **Exports can contain secrets.** People type API keys and tokens into tags and variables. Check the files before you commit them.
- **You see the workspace, not the live version.** The export includes changes that are not published yet.
- **Use one folder for each container.** A second container in the same folder replaces the files of the first. Set the folder with `--output`.
- **Some things are missing.** The export does not include folders, built-in variables, built-in triggers, zones and Google tag configurations.
- **It is not a snapshot.** The export reads one list after the other. If somebody edits the workspace in that half minute, run it again.
- **It is not a backup.** Tag Manager cannot import these files. Use [Google's own export](https://support.google.com/tagmanager/answer/6106997) for that.

## Remove

Remove the service account from the container in Tag Manager. Then log out and delete it.

```sh
gcloud auth application-default revoke
gcloud iam service-accounts delete gtm-export@your-project-id.iam.gserviceaccount.com \
  --project your-project-id
```

## Tests

The tests use a fake API, so they need no login and no network.

```sh
.venv/bin/python -m unittest
```
