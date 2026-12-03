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



### Api Tests (tests using http)
* `/tests/integration/api_tests/types.py` - Protocol Schemes for tests

* `/tests/integration/api_tests/users/test_login.py` - Tests for `url/api/login`
  * `test_login__ok`
  * `test_login__wrong_creds__returns_unauthorized`

* `/tests/integration/api_tests/users/test_logout.py` - Tests for `url/api/logout`
  * `test_logout__ok`

* `/tests/integration/api_tests/users/test_refresh.py` - Tests checking refresh token
  * `test_refresh_token__ok`
  * `test_refresh_token__wrong_token__returns_unauthorized`

* `/tests/integration/api_tests/users/test_register_validation.py` - Parametrize tests for `/api/register` router
  * `test_register_validation__various_fields`

* `/tests/integration/api_tests/users/test_register.py` - Tests for `/api/register` router
  * `test_register__ok`
  * `test_register__duplicate__returns_conflict`

* `/tests/integration/api_tests/vaults/test_vault_security.py` - Tests for `/api/vaults` access, bearer and vault token authorization
  * `test__get_non_existing_vault__404`
  * `test__get_vault__200`
  * `test__get_vault__401`
  * `test__get_vaults__200`
  * `test__get_vaults__401`
  * `test__rename_vault_without_vault_token__401`
  * `test__delete_vault_without_vault_token__401`
  * `test__get_another_users_vault__404`
  * `test__delete_another_users_vault_with_stolen_vault_token__404`
  * `test__delete_vault_with_another_users_vault_token__404`
  * `test__rename_vault_with_mismatched_vault_token__404`

---

## Missing Tests

### Unit Tests:
* *(пусто)*

### Integrational Tests:
* *(пусто)*

### Api Tests: *(Priority: Critical)*
* **Vaults:**
  * Попытка управлять несуществующим vault (partly done)
  * Попытка управлять имея только bearer token (done)
  * Попытка управлять имея только vault token (partly done)
  * Добавить тест на подмену vault_id при get_vault и get_vaults (partly done)
  * Добавить тест на подмену токена в vault actions (partly done)

### Web Tests: *(Priority: High)*
* `/web/register`
* `/web/login` (куки выдаются с httpOnly, secure, lax)
* `/web/logout`
* `/web/refresh` (куки выдаются с httpOnly, secure, lax)
* CRUD паролей внутри сейфа (`/web/vaults/{vault_id}/passwords/*`):
  * Полный цикл: unlock (получение vault_token в куку) -> add -> get -> update -> delete.
  * Попытка вызвать любой из этих роутов без разблокировки сейфа (без vault_token в куках) -> 401.
