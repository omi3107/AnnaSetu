"""$connect authorizer: Cognito ID token + held role (ticket 05, D76)."""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from annasetu.adapters.cognito_tokens import CognitoTokenVerifier
from annasetu.adapters.role_memberships import RoleMemberships
from annasetu.handlers.websocket.authorizer import authorize

REGION, POOL, CLIENT = "ap-south-1", "ap-south-1_TEST", "client-123"
ISSUER = f"https://cognito-idp.{REGION}.amazonaws.com/{POOL}"
ARN = "arn:aws:execute-api:ap-south-1:123:abc/v1/$connect"

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(key=KEY, **claims):
    now = int(time.time())
    body = {
        "sub": "u1",
        "aud": CLIENT,
        "iss": ISSUER,
        "token_use": "id",
        "iat": now,
        "exp": now + 600,
    } | claims
    return jwt.encode(body, key, algorithm="RS256")


@pytest.fixture
def verifier():
    return CognitoTokenVerifier(
        region=REGION, user_pool_id=POOL, client_id=CLIENT, signing_key=lambda _t: KEY.public_key()
    )


@pytest.fixture
def memberships(ddb, core_table):
    for sk, status in (
        ("ROLE#SITE_INCHARGE#SITE1", "ACTIVE"),
        ("ROLE#DONOR#D1", "SUSPENDED"),
        ("ROLE#PLATFORM_ADMIN", "ACTIVE"),
    ):
        ddb.put_item(
            TableName=core_table,
            Item={"pk": {"S": "USER#u1"}, "sk": {"S": sk}, "status": {"S": status}},
        )
    return RoleMemberships(ddb, table=core_table)


def call(verifier, memberships, tok, role="SITE_INCHARGE:SITE1"):
    event = {"methodArn": ARN, "queryStringParameters": {"token": tok, "role": role}}
    return authorize(event, verifier=verifier, memberships=memberships)


def effect(result):
    return result["policyDocument"]["Statement"][0]["Effect"]


def test_valid_token_and_held_role_is_allowed_with_context(verifier, memberships):
    out = call(verifier, memberships, token())
    assert effect(out) == "Allow"
    assert out["policyDocument"]["Statement"][0]["Resource"] == ARN
    assert out["context"] == {"userId": "u1", "role": "SITE_INCHARGE", "scopeId": "SITE1"}


def test_unscoped_platform_admin(verifier, memberships):
    out = call(verifier, memberships, token(), role="PLATFORM_ADMIN")
    assert effect(out) == "Allow" and out["context"]["scopeId"] == ""


@pytest.mark.parametrize(
    "tok",
    [
        "",
        "not-a-jwt",
        token(key=OTHER_KEY),
        token(exp=int(time.time()) - 10),
        token(aud="someone-else"),
        token(iss="https://evil.example"),
        token(token_use="access"),
    ],
    ids=["empty", "garbage", "wrong-key", "expired", "audience", "issuer", "access-token"],
)
def test_bad_tokens_are_denied(verifier, memberships, tok):
    assert effect(call(verifier, memberships, tok)) == "Deny"


@pytest.mark.parametrize("role", ["SITE_INCHARGE:SITE2", "DONOR:D1", "VOLUNTEER:ORG1", "", "X"])
def test_role_not_held_or_not_active_is_denied(verifier, memberships, role):
    assert effect(call(verifier, memberships, token(), role=role)) == "Deny"


def test_no_user_pool_configured_fails_closed(memberships):
    assert effect(call(None, memberships, token())) == "Deny"


def test_hs256_token_is_refused(verifier, memberships):
    forged = jwt.encode(
        {"sub": "u1", "aud": CLIENT, "iss": ISSUER, "token_use": "id", "iat": 0, "exp": 2**40},
        "s" * 32,
        algorithm="HS256",
    )
    assert effect(call(verifier, memberships, forged)) == "Deny"
