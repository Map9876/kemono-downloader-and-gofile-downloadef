# EdgeOne CLI Command Reference

## Installation

```bash
npm install -g edgeone
```

Verify: `edgeone -v`

## Login

```bash
edgeone login
```

Follow prompts to select Global (international) or China region, then complete browser-based auth.

Check current account: `edgeone whoami`

Switch account: `edgeone switch`

## Project Commands

### Initialize

```bash
edgeone pages init
```

Creates `edge-functions/` or `cloud-functions/` directories with example functions.

### Link Project

```bash
edgeone pages link
```

Associates local project with an existing EdgeOne Pages project for KV storage and env variable sync.

Alternative with token: `edgeone pages link -t <token>`

### Local Development

```bash
edgeone pages dev
```

Starts local dev server on port 8088. Reads `edgeone.json` devCommand first, then `package.json` dev script.

## Deployment

### Standard Deploy

```bash
edgeone pages deploy [directoryOrZip] -n <projectName> -t <token> [-e <env>]
```

| Parameter | Required | Description |
|---|---|---|
| `directoryOrZip` | No | Folder or ZIP path. If omitted, auto-builds from project root. |
| `-n, --name` | Yes | Project name. Auto-creates if not exists. |
| `-t, --token` | Yes | API Token. |
| `-e, --env` | No | `production` (default) or `preview`. |

### Examples

```bash
# Deploy production
edgeone pages deploy ./dist -n my-project -t TOKEN

# Deploy preview
edgeone pages deploy ./dist -n my-project -t TOKEN -e preview

# Deploy single HTML (wrap in folder as index.html first)
mkdir -p /tmp/deploy && cp page.html /tmp/deploy/index.html
edgeone pages deploy /tmp/deploy -n my-project -t TOKEN
```

### Deploy Output

Successful deployment outputs:

```
EDGEONE_DEPLOY_URL=https://<project>.edgeone.run?eo_token=xxx&eo_time=xxx
EDGEONE_DEPLOY_TYPE=preset
EDGEONE_PROJECT_ID=pages-xxxxxxxxxxxx
```

And a console management URL for the deployment.

## Environment Variables

```bash
# List all env vars from console
edgeone pages env ls

# Pull env vars to local .env file
edgeone pages env pull

# Pull to specific file
edgeone pages env pull -f .env.prod

# Add env var
edgeone pages env add KEY value

# Remove env var
edgeone pages env rm KEY
```

## Pages Functions

### Edge Functions (run at edge)

Located in `edge-functions/` directory.

### Cloud Functions (run on cloud)

Located in `cloud-functions/` directory. Supports Node.js, Python, Go.

### Access Functions from Frontend

```javascript
// Path matches the function file path under edge-functions/ or cloud-functions/
fetch('/api/my-functions', {
    method: 'POST',
    body: JSON.stringify({ data: 'example' }),
})
```

## edgeone.json Configuration

Key fields:

```json
{
  "devCommand": "npm run dev",
  "buildCommand": "npm run build",
  "outputDirectory": "dist"
}
```

## API Token

Generate from EdgeOne Pages Console > API Token section.

Used for CI/CD pipelines where browser-based login is not possible.

## Troubleshooting

| Issue | Solution |
|---|---|
| `MethodNotAllowed` | Check API token validity and permissions |
| Project already exists | Normal - CLI reuses existing project |
| Deploy timeout | Wait 1-3 minutes, deployment takes time |
| npm install fails | Ensure Node.js >= 16 and network access |
| Dev service startup limits | Avoid频繁restart; use hot reload within running dev server |
