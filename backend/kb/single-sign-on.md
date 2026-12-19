# Single sign-on

## Availability
Single sign-on with SAML 2.0 is included in the Studio plan only. Starter and Team plans sign in with email and password, optionally with two-step verification.

## Setting up SAML
The account owner opens Settings > Security > SAML and copies the ACS URL and entity ID into the identity provider. Then upload the identity provider metadata XML. Use "Test connection" before enforcing SSO.

## Enforcing SSO
Once SSO is enforced, password sign-in is disabled for everyone except the account owner, who keeps a password as a break-glass route. Users who sign in through SSO for the first time are created with the Staff role.

## Certificate expiry
If sign-in fails with "signature invalid", the identity provider certificate has usually been rotated. Upload the new metadata XML under Settings > Security > SAML. The owner can still sign in with their password to do this.
