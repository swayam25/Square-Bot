from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "saved_queue" (
    "id" SERIAL NOT NULL PRIMARY KEY,
    "tracks" JSONB NOT NULL,
    "reason" VARCHAR(16) NOT NULL,
    "saved_at" TIMESTAMPTZ NOT NULL,
    "guild_id" INT NOT NULL UNIQUE REFERENCES "guild" ("id") ON DELETE CASCADE
);
COMMENT ON TABLE "saved_queue" IS 'What was left playing when the player stopped on its own, one per server, so the web player can resume it.';
        CREATE TABLE IF NOT EXISTS "song_play" (
    "id" SERIAL NOT NULL PRIMARY KEY,
    "identifier" VARCHAR(255) NOT NULL,
    "source" VARCHAR(32) NOT NULL,
    "title" TEXT NOT NULL,
    "author" TEXT NOT NULL,
    "uri" TEXT,
    "artwork_url" TEXT,
    "length_ms" BIGINT NOT NULL,
    "is_stream" BOOL NOT NULL,
    "plays" INT NOT NULL,
    "last_played_at" TIMESTAMPTZ NOT NULL,
    "guild_id" INT NOT NULL REFERENCES "guild" ("id") ON DELETE CASCADE,
    CONSTRAINT "uid_song_play_guild_i_cfe0b4" UNIQUE ("guild_id", "identifier")
);
COMMENT ON TABLE "song_play" IS 'One row per song a server has played, for the player''s Jump back in and Popular shelves. No member is kept.';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "song_play";
        DROP TABLE IF EXISTS "saved_queue";"""


MODELS_STATE = (
    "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"
)
