# Secure the Agent with XSUAA

## Overview

Your agent is now deployed on SAP BTP and reachable at a public URL — which means **anyone with that URL can run investigations on it**. In a production scenario you want only authorized users and systems to call it.

In this exercise you'll add authentication and authorization using SAP's **Authorization and Trust Management Service (XSUAA)**. XSUAA acts as the OAuth 2.0 authorization server: callers must present a valid access token that carries the right scope before the agent will do any work.

By the end of this exercise your agent will:

- ✅ Reject requests without a valid token (`401`)
- ✅ Reject tokens that lack the required scope (`403`)
- ✅ Keep the health and Agent Card endpoints open for discovery

---

## SAP Authorization and Trust Management service

The SAP Authorization and Trust Management service (XSUAA) provides functionality for administering and assigning application authorizations. It acts as the OAuth 2.0 authorization server and is a typical reuse service: the service broker creates a dedicated service instance for each application, and every app that wants to enforce authorizations binds to its own instance.

Before we touch `server.py`, we'll define the security descriptor and create the service instance in SAP BTP.

👉 Create a file in the `starter-project` folder called `xs-security.json` with the contents below. This declares the scope we expect in the access token — we'll validate it in `server.py`.

```json
{
  "xsappname": "investigator-graph-[your-username]",
  "tenant-mode": "dedicated",
  "scopes": [
    { "name": "$XSAPPNAME.run", "description": "Run investigation" }
  ],
  "role-templates": [
    { "name": "Investigator", "scope-references": ["$XSAPPNAME.run"] }
  ],
  "authorities": ["$XSAPPNAME.run"]
}
```

> ☝️ Replace `[your-username]` with your unique identifier (the same one you used for the app name in Exercise 08). The `xsappname` must be unique within your subaccount.

👉 Create the XSUAA service instance:

```bash
cf create-service xsuaa application investigator-xsuaa-$(echo "$USER_NAME" | cut -d '@' -f 1 | tr -d '.') -c xs-security.json
```

> ☝️ On Windows without BAS, `$USER_NAME` is not available — replace the whole `$(…)` expression with your own identifier, e.g. `investigator-xsuaa-yourname`.

👉 Verify it was created — run `cf services` and look for `investigator-xsuaa-[your-username]` in the list.

---

## Update the `manifest.yml`

Next, bind the new service instance to your application by adding it to the `services` section of `manifest.yml`. Replace `[your-username]` with your identifier.

```yaml
services:
  - generative-ai-hub
  - investigator-xsuaa-[your-username]
```

---

## Update the `requirements.txt`

To validate the incoming token in Python we'll use the `sap-xssec` library, and `cfenv` to read the bound XSUAA service's credentials from the environment.

👉 Add these two lines to `requirements.txt`:

```txt
sap-xssec==4.5.0
cfenv==0.5.3
```

⏱️ Take a moment to skim the [sap-xssec library](https://github.com/SAP/cloud-pysec) and its API — especially `xssec.create_security_context(access_token, uaa_service)` and `SecurityContext.check_scope(scope)`, which we use to validate the token.

---

## Update the `server.py` Code

Now we'll validate incoming requests: check for an access token in the `Authorization` header, validate it against the XSUAA service, and confirm it carries the required scope.

👉 First, add these imports near the top of `server.py`:

```python
from fastapi import Request
from fastapi.responses import JSONResponse
from sap import xssec
import cfenv
```

👉 Then, **directly after** the line that builds the app (`app = A2AFastAPIApplication(...).build()`), read the bound XSUAA service and add the authentication middleware:

```python
# Read the bound XSUAA service once at startup; every request is checked against it.
env = cfenv.AppEnv()
xsuaa_service = env.get_service(label="xsuaa")
xsappname = xsuaa_service.credentials["xsappname"]


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    # Agent discovery and health stay open so A2A clients (and Joule) can fetch the Agent Card unauthenticated.
    if request.url.path in ("/health", "/.well-known/agent-card.json", "/.well-known/agent.json"):
        return await call_next(request)

    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not token:
        return JSONResponse(status_code=401, content={"detail": "Missing token"})

    try:
        security_context = xssec.create_security_context(token, xsuaa_service.credentials)
        if not security_context.check_scope(f"{xsappname}.run"):
            return JSONResponse(status_code=403, content={"detail": "Missing required scope"})
    except Exception as e:
        return JSONResponse(status_code=401, content={"detail": str(e)})

    return await call_next(request)
```

This middleware runs for every incoming request. It lets `/health` and the Agent Card endpoints through unauthenticated (so health checks and agent discovery keep working), then requires every other request to carry a valid Bearer token with the `<xsappname>.run` scope. Any failure returns a clear `401` or `403`.

> 💡 **Why keep the Agent Card open?** A2A clients — including Joule — fetch `/.well-known/agent-card.json` to discover what your agent can do *before* they ever authenticate. If that endpoint required a token, discovery would fail. Only the actual investigation calls are protected.

⏱️ Take some time to review the changes and understand the authentication flow.

---

## Redeploy the Agent

👉 Redeploy with the new binding and code:

```bash
cf push "investigator-graph-$(echo "$USER_NAME" | cut -d '@' -f 1 | tr -d '.')"
```

Once deployment finishes, requests to the investigation endpoint require an `Authorization: Bearer <token>` header. The `/health` and Agent Card endpoints remain open.

---

## Get an Access Token and Test

To call the secured agent you need a token from your XSUAA instance. Create a service key, read its credentials, and request a token with the **client credentials** grant.

👉 Create and read a service key:

```bash
cf create-service-key investigator-xsuaa-$(echo "$USER_NAME" | cut -d '@' -f 1 | tr -d '.') investigator-key
cf service-key investigator-xsuaa-$(echo "$USER_NAME" | cut -d '@' -f 1 | tr -d '.') investigator-key
```

This prints a `clientid`, `clientsecret`, and `url`. 👉 Request a token:

```bash
curl -s -X POST '<url>/oauth/token' \
  -d 'grant_type=client_credentials' \
  -d 'client_id=<clientid>' \
  -d 'client_secret=<clientsecret>' | jq -r '.access_token'
```

👉 Call the agent with that token in the `Authorization` header:

```bash
curl --request POST \
  --url https://investigator-graph-[your-username].cfapps.eu10-004.hana.ondemand.com/ \
  --header 'authorization: Bearer <your-access-token>' \
  --header 'content-type: application/json' \
  --data '{
  "jsonrpc": "2.0",
  "id": "33686a6b-ee4c-4a7a-86e3-83e2381665f2",
  "method": "message/send",
  "params": {
    "message": {
      "role": "user",
      "parts": [
        {
          "data": {
            "user_request": "Investigate the art theft at the museum",
            "suspect_names": "Sophie Dubois, Marcus Chen, Viktor Petrov"
          }
        }
      ],
      "messageId": "039444fe-4d65-4ba6-8a46-8a51494d1690"
    }
  }
}'
```

![Calling agent via OAuth](../data/images/calling-agent-oauth.png)

👉 Try it **without** the `Authorization` header — you should get a `401 Missing token`. That's your proof the agent is now protected.

---

## If You Integrated Joule (Exercise 09)

The Joule integration from Exercise 09 used a BTP Destination with `Authentication: NoAuthentication`. Now that the agent requires a token, that destination will get a `401`.

👉 Update your destination (**Connectivity → Destinations** in the BTP cockpit) to authenticate with client credentials:

| Field | Value |
|---|---|
| **Authentication** | `OAuth2ClientCredentials` |
| **Token Service URL** | `<url>/oauth/token` (the `url` from your service key, with `/oauth/token` appended) |
| **Client ID** | `clientid` from the service key |
| **Client Secret** | `clientsecret` from the service key |

> 💡 The destination now fetches a token automatically before each call, so Joule keeps working against the secured agent — no code change needed on the Joule side.

---

## Resources

- [SAP Authorization and Trust Management Service (XSUAA)](https://help.sap.com/docs/btp/sap-business-technology-platform/sap-authorization-and-trust-management-service-in-cloud-foundry-environment)
- [cloud-pysec (sap-xssec) on GitHub](https://github.com/SAP/cloud-pysec)
- [Defining Scopes with xs-security.json](https://help.sap.com/docs/btp/sap-business-technology-platform/application-security-descriptor-configuration-syntax)
- [OAuth2ClientCredentials Destinations](https://help.sap.com/docs/connectivity/sap-btp-connectivity-cf/http-destinations)
