"""Check a Cognito ID token (RS256, issuer, audience, expiry, token_use)."""

from collections.abc import Callable
from typing import Any

import jwt


class InvalidToken(Exception):
    pass


class CognitoTokenVerifier:
    def __init__(
        self,
        *,
        region: str,
        user_pool_id: str,
        client_id: str,
        signing_key: Callable[[str], Any] | None = None,
    ) -> None:
        self._issuer = f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}"
        self._client_id = client_id
        if signing_key is None:
            jwks = jwt.PyJWKClient(f"{self._issuer}/.well-known/jwks.json", cache_keys=True)

            def signing_key(token: str) -> Any:
                return jwks.get_signing_key_from_jwt(token).key

        self._signing_key = signing_key

    def verify(self, token: str) -> dict[str, Any]:
        """Claims of a valid ID token; raises InvalidToken otherwise."""
        try:
            claims = jwt.decode(
                token,
                self._signing_key(token),
                algorithms=["RS256"],
                audience=self._client_id,
                issuer=self._issuer,
                options={"require": ["exp", "iat", "sub", "token_use"]},
            )
        except (jwt.PyJWTError, ValueError) as e:
            raise InvalidToken(str(e)) from None
        if claims.get("token_use") != "id":
            raise InvalidToken("not an ID token")
        return claims
