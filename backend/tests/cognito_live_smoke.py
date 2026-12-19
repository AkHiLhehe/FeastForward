"""Interactively verify Cognito sign-in and profile ownership; never prints tokens."""
import argparse
import getpass
import json
import urllib.error
import urllib.request
from uuid import uuid4
import keyring
import boto3
from botocore import UNSIGNED
from botocore.config import Config
from botocore.exceptions import ClientError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--api", required=True)
    parser.add_argument("--region", default="ap-south-1")
    args = parser.parse_args()
    client = boto3.client("cognito-idp", region_name=args.region,
                          config=Config(signature_version=UNSIGNED))
    email = "haribhaski@gmail.com"
    password = keyring.get_password("FeastForward", email)

    if not password:
        raise RuntimeError("Password not found in Keychain")
    if False:
        try:
            client.sign_up(ClientId=args.client_id, Username=email,
                           Password=password,
                           UserAttributes=[{"Name": "email", "Value": email}])
            print("Check your inbox for the confirmation code.")
        except client.exceptions.UsernameExistsException:
            print("User already exists; continuing.")

    def sign_in():
        return client.initiate_auth(
            ClientId=args.client_id, AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": email, "PASSWORD": password},
        )

    try:
        auth = sign_in()
    except client.exceptions.UserNotConfirmedException:
        client.confirm_sign_up(
            ClientId=args.client_id, Username=email,
            ConfirmationCode=input("Email confirmation code: ").strip(),
        )
        auth = sign_in()

    if "AuthenticationResult" not in auth:
        raise RuntimeError("Additional Cognito challenge: " + str(auth.get("ChallengeName")))
    token = auth["AuthenticationResult"]["AccessToken"]

    def call(path, data=None, headers=None, authenticated=True):
        hdr = {"Content-Type": "application/json"}
        if authenticated:
            hdr["Authorization"] = "Bearer " + token
        hdr.update(headers or {})
        req = urllib.request.Request(
            args.api.rstrip("/") + path, headers=hdr,
            data=json.dumps(data).encode() if data is not None else None,
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    status, _ = call("/profile", authenticated=False)
    assert status in (401, 403), status
    status, profile = call("/profile")
    if status == 404:
        status, profile = call("/organisations", {
            "name": "Demo Donor", "role": "DONOR", "city": "Coimbatore",
            "latitude": 11.0168, "longitude": 76.9558,
        })
        assert status == 201, (status, profile)
        print("PASS: demo donor profile created")
    else:
        assert status == 200, (status, profile)
    status, actual = call("/profile", headers={"X-Organisation-ID": str(uuid4())})
    assert status == 200 and actual["organisation_id"] == profile["organisation_id"]
    print("PASS: access token authenticated; forged organisation header ignored")
    print("PASS: unauthenticated profile request rejected")
    print("Organisation ID:", profile["organisation_id"])
    # This demo account and its profile intentionally persist for frontend testing.


if __name__ == "__main__":
    try:
        main()
    except ClientError as error:
        print("Cognito error:", error.response["Error"]["Code"])
        raise SystemExit(1)
