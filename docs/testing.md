### Command to up test-db:
```bash
docker compose -f tests/test-docker-compose.yml --env-file tests/.test.env up db -d
```

---

## Unit Tests

* `/tests/unit_tests/test_jwt.py` - Tests for `/backend/services/jwt_service.py`
  * `test_create_access_token__returns_token`
  * `test_create_access_token__payload_has_sub_sid_exp_type`
  * `test_verify_token__valid_token__returns_data`

* `/tests/unit_tests/test_passwords_crypto.py` - Tests for `/backend/password_manager/core/crypto.py`
  * `test_create_random_salt__different_salt`
  * `test_create_and_decrypt_dek`
  * `test_encrypt_decrypt_passwords`

* `/tests/unit_tests/test_secrets.py` - Tests for `/backend/services/secrets.py`
  * `test_hash_password__returs_str`
  * `test_hash_password__different_passwords__different_hashes`
  * `test_hash_password__same_passwords__different_hashes`
  * `test_verify_password__ok`
  * `test_verify_password__wrong_password`

---

## Integration Tests

* `/tests/integration/password_tool/test_password_tool.py` - Tests for `/backend/password_manager/password_tool.py` (password tool + database)
  * `test_add_command`
  * `test_get_command`
  * `test_edit_command`
  * `test_delete_command`
  * `test_get_few_passwords`
  * `test_delete_few_passwords`


* `/tests/integration/types.py` - Protocol Schemes for tests

### Api Tests (tests using http)
* `/tests/integration/api_tests/users/test_deactivate_user.py` - Tests for `url/api/users/me/deactivate`
  * `test_deactivate_user__ok`
  * `test_deactivate_user__parametrize`

* `/tests/integration/api_tests/users/test_login.py` - Tests for `url/api/login`
  * `test_login__ok`
  * `test_login__wrong_creds__returns_unauthorized`

* `/tests/integration/api_tests/users/test_logout.py` - Tests for `url/api/logout`
  * `test_logout__ok`

* `/tests/integration/api_tests/users/test_refresh.py` - Tests checking refresh token
  * `test_refresh_token__ok`
  * `test_refresh_token__wrong_token__returns_unauthorized`


* `/tests/integration/api_tests/users/test_register.py` - Tests for `/api/register` router
  * `test_register__ok`
  * `test_register__duplicate__returns_conflict`
  * `test_register__without_telegram_id__201`
  * `test_register_validation__various_fields`

* `/tests/integration/api_tests/users/test_change_password.py` - Tests for `/api/change-password` router
  * `test_change_password__ok`

* `/tests/integration/api_tests/vaults/test_vault_security.py` - Tests for `/api/vaults` access, bearer and vault token authorization
  * `test__get_non_existing_vault__404`
  * `test__get_vault__200`
  * `test__get_vault__401`
  * `test__get_vaults__200`
  * `test__get_vaults__401`
  * `test__delete_vault_without_vault_token__401`
  * `test__get_another_users_vault__404`
  * `test__vault_action_without_vault_token__401`
  * `test__vault_action_with_mismatched_vault_token__404`
  * `test__vault_actions_with_stolen_vault_token__parametrize`
  * `test__vault_actions_ok__parametrize`
  * `test__vault_actions_missing_bearer_token__parametrize`
  * `test__vault_actions_bearer_session_is_not_active__parametrize`
  * `test__vault_actions_with_expired_vault_token__parametrize`
  * `test__vault_actions_with_swapped_tokens__parametrize`

* `/tests/integration/api_tests/vaults/test_vault_functional.py` - Functional tests for `/api/vaults` endpoints (CRUD, unlock, push/pull)
  * `test__create_vault__ok`
  * `test__create_duplicate_vault__ok`
  * `test__create_vault_with_wrong_salt__422`
  * `test__create_vault_with_wrong_dek__422`
  * `test__get_vaults__ok`
  * `test__delete_vault__ok`
  * `test__rename_vault__ok`
  * `test__change_pin_vault__ok`
  * `test__download_vault__ok`
  * `test__vault_status__ok`
  * `test__unlock_vault__ok`
  * `test__push_vault`
  * `test__pull_vault`


### Web Tests (tests using http)
* `/tests/integration/web_tests/conftest.py` - fixtures for cookies

* `/tests/integration/web_tests/users/test_change_password.py` - Tests for `/web/change-password` router
  * `test_change_password__ok`

* `/tests/integration/web_tests/users/test_login.py` - Tests for `/web/login` router and auth cookies
  * `test_login__ok`

* `/tests/integration/web_tests/users/test_logout.py` - Tests for `/web/logout` router, cookie clearing and session deactivation
  * `test_logout__ok`

* `/tests/integration/web_tests/users/test_refresh.py` - Tests for `/web/refresh` router and auth cookie rotation
  * `test_refresh__ok`

* `/tests/integration/web_tests/vaults/test_vault_security.py` - Tests for `/web/vaults` access, bearer and vault token authorization
  * `test__get_non_existing_vault__404`
  * `test__get_vaults__200`
  * `test__get_vaults__401`
  * `test__delete_vault_without_vault_token__401`
  * `test__get_another_users_vault__404`
  * `test__vault_action_without_vault_token__401`
  * `test__vault_action_with_mismatched_vault_token__404`
  * `test__vault_actions_with_stolen_vault_token__parametrize`
  * `test__vault_actions_ok__parametrize`
  * `test__vault_actions_missing_bearer_token__parametrize`
  * `test__vault_actions_bearer_session_is_not_active__parametrize`
  * `test__vault_actions_with_expired_vault_token__parametrize`
  * `test__vault_actions_with_swapped_tokens__parametrize`

* `/tests/integration/web_tests/vaults/test_vault_functional.py` - Functional tests for `/web/vaults` endpoints (CRUD, info, download, status, unlock)
  * `test__create_vault__ok`
  * `test__create_duplicate_vault__409`
  * `test__get_vaults__ok`
  * `test__get_vault_info__ok`
  * `test__delete_vault__ok`
  * `test__rename_vault__ok`
  * `test__change_pin_vault__ok`
  * `test__download_vault__ok`
  * `test__vault_status__ok`
  * `test__unlock_vault__ok`

* `/tests/integration/web_tests/vaults/passwords/test_passwords_funcrional.py` - Functional tests for `/web/vaults/{vault_id}/passwords` endpoints (add, get, update, delete)
  * `test__add_password__ok`
  * `test__add_password__parametrize`
  * `test__get_passwords__parametrize`
  * `test__delete_password__parametrize`
  * `test__update_password__parametrize`

* `/tests/integration/web_tests/vaults/passwords/test_passwords_security.py` - Security tests for `/web/vaults/{vault_id}/passwords` endpoints (auth cookies, token confusion, IDOR, expired/inactive sessions)
  * `test__missing_bearer_cookie__401`
  * `test__missing_vault_cookie__401`
  * `test__swapped_tokens__401`
  * `test__non_exist_vault__404`
  * `test__mismatched_vault_token__404`
  * `test__another_users_vault__404`
  * `test__stolen_vault_token__404`
  * `test__bearer_session_is_not_active__401`
  * `test__expired_vault_token__401`
  * `test__corrupted_vault_token__401`


---

## Missing Tests

### Web Tests:
* *(пусто)*

### Api Tests: 
* *(пусто)*

### Unit Tests:
* *(пусто)*

### Integrational Tests:
* *(пусто)*
