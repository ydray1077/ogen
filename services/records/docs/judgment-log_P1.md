# records — judgment log, step 1

- Login answers the same 401 `BAD_CREDENTIALS` for an unknown email and a wrong password, and checks a dummy bcrypt hash for unknown emails so timing does not reveal which emails exist.
- `X-Staff-Id` that is not a number is a 401, not a 422: it is an identity problem, not a body problem.
- Seed passwords use bcrypt rounds=4 to keep tests fast; they are demo-only.
