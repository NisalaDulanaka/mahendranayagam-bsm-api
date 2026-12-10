"""SES identity for transactional email (PDF §9.4, §12.5 — access-request approval emails).

Phase 1 scaffold: verifies a single sender email address by default (SES sandbox mode — can only send
to other verified addresses until production access is granted). Switch to a verified domain identity
once the client's sending domain is known; that also removes the sandbox's "verified recipients only"
limit once combined with a production-access request.

**Start the SES production-access request as soon as there's a real AWS account** — approval can take
a day or more, and nothing in the access-request feature can be demoed to the client until it's granted.
"""

from aws_cdk import Stack
from aws_cdk import aws_ses as ses
from constructs import Construct

from environments import Environment


class EmailStack(Stack):
    # deploy_env is unused for now — an SES email identity's "name" is the address itself, so there's
    # nothing to suffix. Kept for a uniform stack signature (and for a domain identity / config set later).
    def __init__(
        self, scope: Construct, construct_id: str, *, deploy_env: Environment, **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        sender_email = self.node.try_get_context("sesIdentity") or "placeholder@example.com"

        self.identity = ses.EmailIdentity(
            self,
            "SenderIdentity",
            identity=ses.Identity.email(sender_email),
        )
        # NOTE: `sender_email` is a placeholder until overridden with `-c sesIdentity=you@realdomain.com`.
        # SES sends a verification email to this address on first deploy — it must be checked and
        # clicked before any email can actually be sent from this identity.

        self.sender_email = sender_email
