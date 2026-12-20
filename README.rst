===================
python-matrix-rmapi
===================

Matrix service RASENMAEHER integration API service. Serves as a reference implementation for a new integration into the deploy app ecosystem.

Operation
---------

matrixrmapi is the Deploy App integration layer for Matrix/Synapse. It has two responsibilities:

1. **Synapse bootstrap** — on startup it registers an admin bot, creates the deployment's Space and rooms,
   and configures their state.
2. **User lifecycle** — it receives CRUD callbacks from Rasenmaeher over mTLS and reflects each event into
   Synapse.

Authentication
^^^^^^^^^^^^^^

All ``/api/v1/users/*`` endpoints require a valid mTLS client certificate whose CN matches the Rasenmaeher
service certificate (taken from the kraftwerk manifest). Any other caller receives ``403 Forbidden``.

Startup sequence
^^^^^^^^^^^^^^^^

The startup runs as a background task so the HTTP server is available immediately::

    1. Poll GET /health on MAS and Synapse until they respond 200 (up to 5 minutes each).
    2. Acquire a file lock; ensure the bot user exists in MAS and create its access token
       via the MAS admin API (held in memory, replaced automatically before expiry).
    3. Remove rate-limiting for the bot user so concurrent room operations never hit 429.
    4. Ensure the Space and four rooms exist (creates them if missing, looks them up by
       alias otherwise).
    5. Apply idempotent state events to every room: name, encryption, join rules,
       history visibility, topics.
    6. Expose ``app.state.rooms`` — this is the gate that CRUD endpoints check.
    7. Drain any promotions/demotions that arrived while rooms were not yet ready
       (see "Deferred queue" below).

The admin bot must always outrank the admins it manages (who are at level 100), because the
Matrix spec forbids lowering the power level of a user at an equal-or-higher level. How that
is achieved depends on the homeserver's default room version, which is read once from
``GET /_matrix/client/v3/capabilities``:

* Up to room version 11 the bot is created at power level 200 via
  ``power_level_content_override``.
* From room version 12 (MSC4289) the room creator (the bot) holds infinite power
  implicitly, and the server *rejects* any ``m.room.power_levels`` that names the creator.

Rooms created
^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1

   * - Key
     - Alias
     - Notes
   * - space
     - ``#<deployment>-space:<domain>``
     - Top-level Space; join rule: invite
   * - general
     - ``#<deployment>-general:<domain>``
     - Public room; join rule: restricted (Space membership)
   * - helpdesk
     - ``#<deployment>-helpdesk:<domain>``
     - Public room; join rule: restricted (Space membership)
   * - offtopic
     - ``#<deployment>-offtopic:<domain>``
     - Public room; join rule: restricted (Space membership)
   * - admin
     - ``#<deployment>-admin:<domain>``
     - Private room; only admins are joined

All non-space rooms use ``m.megolm.v1.aes-sha2`` encryption and ``joined`` history visibility.

User lifecycle endpoints
^^^^^^^^^^^^^^^^^^^^^^^^

``POST /api/v1/users/created``
    New device certificate created. Force-joins the user to the Space and all three public rooms.
    If Synapse is not yet ready, logs a warning and returns success — ``auto_join_rooms`` in
    ``homeserver.yaml`` will join the user when they first log in via OIDC.

``POST /api/v1/users/revoked``
    Device certificate revoked. Deactivates the user via MAS, erasing them from Synapse
    (their messages are removed) and invalidating their sessions.
    If MAS is not ready yet, returns success with a warning.

``POST /api/v1/users/promoted``
    User promoted to admin in Deploy App. Sets the user's power level to 100 in the Space and
    all public rooms, then force-joins them to the admin channel.
    If Synapse is not yet ready, the action is queued (see "Deferred queue").

``POST /api/v1/users/demoted``
    User demoted from admin. Resets power level to 0 in the Space and public rooms, and kicks
    the user from the admin channel.
    If Synapse is not yet ready, the action is queued (see "Deferred queue").

``PUT /api/v1/users/updated``
    Callsign updated. No-op — a callsign change requires a new Matrix account and is not
    handled automatically.

Deferred queue
^^^^^^^^^^^^^^

Because Synapse takes time to start, ``/promoted`` and ``/demoted`` calls can arrive before
``app.state.rooms`` is set. In that case the uid and action (``"promote"`` or ``"demote"``) are
stored in ``app.state.pending_promotions``. After startup completes and rooms are exposed, the
queue is drained in order. If a user is promoted and then demoted before Synapse is ready, only
the last action survives (the dict key is overwritten).

Configuration
^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1

   * - Environment variable
     - Default
     - Description
   * - ``DOCS_BASE_URL``
     - ``https://docs.opendefence.fi``
     - Start of the guide link in the product description. A deployment that cannot reach the public site names its own copy
   * - ``SYNAPSE_URL``
     - ``http://synapse:8008``
     - Internal URL of the Synapse homeserver
   * - ``MAS_URL``
     - ``http://mas:8081``
     - Internal URL of the MAS internal listener (oauth + admin API)
   * - ``MAS_HEALTH_URL``
     - ``http://mas:8081``
     - Internal URL of the MAS health listener
   * - ``MAS_ADMIN_CLIENT_ID``
     - *(unset)*
     - Admin client id (ULID); the same value is configured in the MAS container
   * - ``MAS_ADMIN_CLIENT_SECRET``
     - *(unset)*
     - Admin client secret; the same value is configured in the MAS container
   * - ``SYNAPSE_BOT_USERNAME``
     - ``matrixrmapi-bot``
     - Local part of the admin bot Matrix user
   * - ``SERVER_DOMAIN``
     - *(from kraftwerk manifest)*
     - Matrix server_name; derived automatically from the product DNS label

Matrix Authentication Service
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Synapse delegates authentication to MAS (`element-hq/matrix-authentication-service`_).
This service uses the MAS admin API at ``MAS_URL`` for user provisioning, deactivation
and bot token creation, authenticating via the ``client_credentials`` grant of an OAuth2
client listed in MAS's ``policy.data.admin_clients``. The admin client id (a ULID, as
required by MAS — a public identifier) comes from
``MAS_ADMIN_CLIENT_ID`` and must match the client configured in MAS, with the shared
secret in ``MAS_ADMIN_CLIENT_SECRET``. The bot token is short-lived, held in memory
only, and replaced automatically before it expires.

.. _element-hq/matrix-authentication-service: https://github.com/element-hq/matrix-authentication-service

Docker
------

For more controlled deployments and to get rid of "works on my computer" -syndrome, we always
make sure our software works under docker.

It's also a quick way to get started with a standard development environment.

SSH agent forwarding
^^^^^^^^^^^^^^^^^^^^

We need buildkit_::

    export DOCKER_BUILDKIT=1

.. _buildkit: https://docs.docker.com/develop/develop-images/build_enhancements/

And also the exact way for forwarding agent to running instance is different on OSX::

    export DOCKER_SSHAGENT="-v /run/host-services/ssh-auth.sock:/run/host-services/ssh-auth.sock -e SSH_AUTH_SOCK=/run/host-services/ssh-auth.sock"

and Linux::

    export DOCKER_SSHAGENT="-v $SSH_AUTH_SOCK:$SSH_AUTH_SOCK -e SSH_AUTH_SOCK"

Creating a development container
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Build image, create container and start it::

    docker build --ssh default --target devel_shell -t matrixrmapi:devel_shell .
    docker create --name matrixrmapi_devel -p 4625:4625 -v `pwd`":/app" -it `echo $DOCKER_SSHAGENT` matrixrmapi:devel_shell
    docker start -i matrixrmapi_devel


In the shell you can start the uvicorn devel server with (binding to 0.0.0.0 is important!)::

    uvicorn "matrixrmapi.app:get_app" --factory --host 0.0.0.0 --port 4625 --reload --log-level debug


prek considerations
^^^^^^^^^^^^^^^^^^^

If working in Docker instead of native env you need to run the prek checks in docker too::

    docker exec -i matrixrmapi_devel /bin/bash -c "prek install"
    docker exec -i matrixrmapi_devel /bin/bash -c "prek run --all-files"

You need to have the container running, see above. Or alternatively use the docker run syntax but using
the running container is faster::

    docker run --rm -it -v `pwd`":/app" matrixrmapi:devel_shell -c "prek run --all-files"

Test suite
^^^^^^^^^^

You can use the devel shell to run py.test when doing development, for CI use
the "tox" target in the Dockerfile::

    docker build --ssh default --target tox -t matrixrmapi:tox .
    docker run --rm -it -v `pwd`":/app" `echo $DOCKER_SSHAGENT` matrixrmapi:tox

Production docker
^^^^^^^^^^^^^^^^^

There's a "production" target as well for running the application, remember to change that
architecture tag to arm64 if building on ARM::

    docker build --ssh default --target production -t matrixrmapi:latest .
    docker run -it --name matrixrmapi -p 4625:4625 matrixrmapi:amd64-latest

Development
-----------

TLDR:

- change to a branch::

    git checkout -b my_branch

- Install project deps and prek hooks::

    uv sync
    uv run prek install
    uv run prek run --all-files

- Activate the project virtual environment::

    source .venv/bin/activate

- Ready to go.

Remember to activate your virtualenv whenever working on the repo, this is needed
because pylint and mypy pre-commit hooks use the "system" python for now (because reasons).

Versioning
^^^^^^^^^^
This repo is **trialing** release-please (https://github.com/googleapis/release-please). Do
**not** try to bump versions by hand, release-please derives the next
SemVer ``MAJOR.MINOR.PATCH`` from Conventional Commit messages (``fix:`` bumps patch, ``feat:`` bumps
minor, ``feat!:`` / ``BREAKING CHANGE:`` bumps major) and opens a release PR. Merging it tags the release,
publishes the Docker image, and attaches the OpenAPI spec (``openapi.json``) to the GitHub release.

Every Conventional Commit lands in the changelog: ``feat``, ``fix`` and ``revert`` get their own
sections, everything else (``perf``, ``chore``, ``docs``, ``ci``, ...) is grouped under *Other Changes*.

Merge PRs with **"Rebase and merge"**, never squash: this preserves the individual commits in git
history and lets release-please parse every Conventional Commit.

Docker image tags reattach the ``+YYMMDD`` build component to the version (e.g. ``1.2.0+260604``),
matching the previous bump-my-version scheme.

Testing a local Synapse server
------------------------------
Aka, how to connect a Matrix client to your server to see how things work out.
1. Make sure you trust your localmaeher's self-signed certs at https://synapse.localmaeher.dev.pvarki.fi:4439/. Navigate to that page, click accept the risk.
2. Run the following command to set up an Element Web service as a client:

    docker run --rm -p 8088:80 \
    -e ELEMENT_WEB_CONFIG='{"default_server_config":{"m.homeserver":{"base_url":"https://synapse.localmaeher.dev.pvarki.fi:4439"}}}' \
    vectorim/element-web

3. Now navigate to http://localhost:8080. Log in to localmaeher's Synapse as usual.
