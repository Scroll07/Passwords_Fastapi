# API & Web Routes

Interactive Swagger UI: `https://localhost/api/docs`

## General Rules

- **API (`/api`):** Designed for the CLI client. Tokens are passed via HTTP headers (`Authorization: Bearer <token>`, `Refresh: <token>`, `Vault: <token>`).
- **Web (`/web`):** Designed for the browser SPA. Tokens are stored in `HttpOnly` + `Secure` cookies (`bearer_token`, `refresh_token`, `vault_token`).
- **Rate Limiting (Nginx):**
  - `/api/login` and `/api/register`: `5 req/min` (`burst=3`)
  - Other `/api/*` routes: `10 req/min` (`burst=15`)
  - `/web/*` routes: `10 req/min` (`burst=30`)
  - Exceeding the limit returns `429 Too Many Requests`.
- **Error Format:** Standard FastAPI JSON error payload `{"detail": "..."}` (plus `status` enum on `push`/`pull` sync conflicts).

---

## JSON API (`/api`)

### Users & Auth
| Method | Path | Auth | Description | Key Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/register` | None | Register a new user account | `201`, `409` |
| `POST` | `/api/login` | None | Authenticate and return `bearer_token` + `refresh_token` | `401` |
| `POST` | `/api/logout` | Bearer | Invalidate active user sessions | `401` |
| `POST` | `/api/refresh` | Refresh | Issue a new `bearer_token` + `refresh_token` pair | `401` |
| `POST` | `/api/change-password` | Bearer | Change account password | `401`, `404` |
| `POST` | `/api/users/me/deactivate` | Bearer | Deactivate current account (`is_active = False`) | `401`, `404` |
| `POST` | `/api/users/me/delete` | Bearer | Permanently delete current user account | `401`, `404` |
| `GET` | `/api/me` | Bearer | Get current user profile data | `401`, `404` |

### Vaults & Sync
| Method | Path | Auth | Description | Key Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/vaults/create` | Bearer | Create a new encrypted vault on the server | `201`, `401`, `409` |
| `GET` | `/api/vaults` | Bearer | List user vaults (supports `sort_by` query param) | `401` |
| `GET` | `/api/vaults/{vault_id}` | Bearer | Get metadata of a specific vault | `401`, `404` |
| `POST` | `/api/vaults/{vault_id}/delete` | Bearer + Vault | Delete a vault | `401`, `404` |
| `POST` | `/api/vaults/{vault_id}/rename` | Bearer + Vault | Rename vault and increment version | `401`, `404` |
| `POST` | `/api/vaults/{vault_id}/change-pin` | Bearer + Vault | Toggle vault `pinned` flag | `401`, `404` |
| `POST` | `/api/vaults/{vault_id}/download` | Bearer + Vault | Download encrypted vault as `.json` attachment | `401`, `404` |
| `POST` | `/api/vaults/{vault_id}/status` | Bearer + Vault | Check if `vault_token` session is still active | `400`, `401` |
| `POST` | `/api/vaults/{vault_id}/unlock` | Bearer | Verify master password and issue `vault_token` | `401`, `404` |
| `POST` | `/api/vaults/push` | Bearer | Push encrypted vault (`CREATED`, `PUSHED`, `UP_TO_DATE`, `OUTDATED`) | `401`, `404`, `409` |
| `POST` | `/api/vaults/pull` | Bearer | Pull encrypted vault (`PULLED`, `UP_TO_DATE`, `LOCAL_AHEAD`) | `401`, `404`, `409` |

---

## Web API (`/web`)

### Frontend Pages (SPA Routes)

| Method | Path | Auth | Description | Key Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | None | Render home page (`HomePage`) | `200` |
| `GET` | `/product` | None | Render product overview page (`ProductPage`) | `200` |
| `GET` | `/how_it_works` | None | Render "How It Works" page (`HowItWorksPage`) | `200` |
| `GET` | `/pricing` | None | Render pricing page (`PricingPage`) | `200` |
| `GET` | `/security` | None | Render security architecture page (`SecurityPage`) | `200` |
| `GET` | `/docs` | None | Render documentation page (`DocsPage`) | `200` |
| `GET` | `/faq` | None | Render FAQ page (`FaqPage`) | `200` |
| `GET` | `/login` | None | Render login page (`LoginPage`) | `200` |
| `GET` | `/register` | None | Render registration page (`RegisterPage`) | `200` |
| `GET` | `/forgot-password` | None | Render password recovery page (`ForgotPasswordPage`) | `200` |
| `GET` | `/vaults` | Bearer (cookie) | Render user vaults dashboard (`VaultsPage`) | `200` |
| `GET` | `/vaults/create` | Bearer (cookie) | Render create vault page (`CreateVaultPage`) | `200` |
| `GET` | `/vaults/:vault_id` | Bearer (cookie) | Render vault unlock form or entries table (`VaultPage`) | `200` |
| `GET` | `/vaults/:vault_id/settings` | Bearer + Vault (cookie) | Render vault settings page (`VaultSettingsPage`) | `200` |
| `GET` | `/vaults/:vault_id/entries/new` | Bearer + Vault (cookie) | Render new password entry form (`CreatePasswordPage`) | `200` |
| `GET` | `/vaults/:vault_id/entries/:service` | Bearer + Vault (cookie) | Render password entry view and edit page (`PasswordPage`) | `200` |

### Users & Sessions
| Method | Path | Auth | Description | Key Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/web/login` | None | Authenticate and set `bearer_token` + `refresh_token` cookies | `401` |
| `POST` | `/web/logout` | Bearer (cookie) | Deactivate sessions, clear cookies, redirect `303` to `/login` | `303`, `401` |
| `POST` | `/web/refresh` | Refresh (cookie) | Rotate `bearer_token` + `refresh_token` cookies | `401` |
| `POST` | `/web/change-password` | None (body) | Verify current password and update account password | `401`, `404` |
| `GET` | `/web/me` | Bearer (cookie) | Get current user profile data | `401`, `404` |

### Vaults
| Method | Path | Auth | Description | Key Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/web/vaults/create` | Bearer (cookie) | Create and encrypt a new vault with master password | `401`, `404`, `409` |
| `GET` | `/web/vaults` | Bearer (cookie) | List user vaults (supports `sort_by` query param) | `401` |
| `DELETE` | `/web/vaults/{vault_id}` | Bearer + Vault (cookies) | Delete vault | `401`, `404` |
| `POST` | `/web/vaults/{vault_id}/rename` | Bearer + Vault (cookies) | Rename vault | `401`, `404` |
| `POST` | `/web/vaults/{vault_id}/unlock` | Bearer (cookie) | Unlock vault with master password and set `vault_token` cookie | `401`, `404` |
| `POST` | `/web/vaults/{vault_id}/status` | Bearer + Vault (cookies) | Check if `vault_token` cookie session is active | `400`, `401` |
| `GET` | `/web/vaults/{vault_id}/info` | Bearer + Vault (cookies) | Get metadata of an unlocked vault | `401`, `404` |
| `POST` | `/web/vaults/{vault_id}/change-pin` | Bearer + Vault (cookies) | Toggle vault `pinned` flag | `401`, `404` |
| `POST` | `/web/vaults/{vault_id}/download` | Bearer + Vault (cookies) | Download vault file | `401`, `404` |

### Passwords (inside unlocked vault)
| Method | Path | Auth | Description | Key Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/web/vaults/{vault_id}/passwords/add` | Bearer + Vault (cookies) | Encrypt and add a new password entry | `401` |
| `POST` | `/web/vaults/{vault_id}/passwords/get` | Bearer + Vault (cookies) | Decrypt and return entries (by `service` or `get_all=True`) | `401` |
| `POST` | `/web/vaults/{vault_id}/passwords/delete` | Bearer + Vault (cookies) | Delete password entry (or all entries via `delete_all=True`) | `401` |
| `POST` | `/web/vaults/{vault_id}/passwords/update` | Bearer + Vault (cookies) | Update an existing password entry | `401` |

---

## System Endpoints
| Method | Path | Auth | Description | Key Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | None | Service health check | `200` |
| `GET` | `/metrics` | Admin | Request count, active requests, and duration metrics | `401`, `403` |