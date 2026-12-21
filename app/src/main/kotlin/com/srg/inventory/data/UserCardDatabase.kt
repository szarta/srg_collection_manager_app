package com.srg.inventory.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

/**
 * Type converters for Room database
 */
class Converters {
    @TypeConverter
    fun fromSpectacleType(value: SpectacleType): String = value.name

    @TypeConverter
    fun toSpectacleType(value: String): SpectacleType = SpectacleType.valueOf(value)

    @TypeConverter
    fun fromDeckSlotType(value: DeckSlotType): String = value.name

    @TypeConverter
    fun toDeckSlotType(value: String): DeckSlotType = DeckSlotType.valueOf(value)
}

/**
 * Database for user's card collection and wishlist
 * Version 2: Added folder-based collection system
 * Version 3: Added deckbuilding system
 * Version 4: Related finishes and related cards
 * Version 5: Collection sync groundwork: foil copies, updated_at, and tombstones
 *            (folder_cards.quantity = 0, folders.deleted = 1) so deletes can sync.
 *            A fresh install copies the bundled cards_initial.db (v4 tables, no Room
 *            version) and takes Room's create path, which never runs migrations, so
 *            the prepackaged-database callback applies the same change first.
 */
@Database(
    entities = [
        UserCard::class,  // Legacy table (kept for migration)
        Folder::class,
        Card::class,
        FolderCard::class,
        DeckFolder::class,
        Deck::class,
        DeckCard::class,
        CardRelatedFinish::class,
        CardRelatedCard::class
    ],
    version = 5,
    exportSchema = false
)
@androidx.room.TypeConverters(Converters::class)
abstract class UserCardDatabase : RoomDatabase() {
    abstract fun userCardDao(): UserCardDao
    abstract fun folderDao(): FolderDao
    abstract fun cardDao(): CardDao
    abstract fun folderCardDao(): FolderCardDao
    abstract fun deckFolderDao(): DeckFolderDao
    abstract fun deckDao(): DeckDao
    abstract fun deckCardDao(): DeckCardDao

    companion object {
        @Volatile
        private var INSTANCE: UserCardDatabase? = null

        private val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(database: SupportSQLiteDatabase) {
                // Create folders table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS folders (
                        id TEXT PRIMARY KEY NOT NULL,
                        name TEXT NOT NULL,
                        is_default INTEGER NOT NULL DEFAULT 0,
                        display_order INTEGER NOT NULL DEFAULT 0,
                        created_at INTEGER NOT NULL
                    )
                """)

                // Create cards table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS cards (
                        db_uuid TEXT PRIMARY KEY NOT NULL,
                        name TEXT NOT NULL,
                        card_type TEXT NOT NULL,
                        rules_text TEXT,
                        errata_text TEXT,
                        is_banned INTEGER NOT NULL DEFAULT 0,
                        release_set TEXT,
                        srg_url TEXT,
                        srgpc_url TEXT,
                        comments TEXT,
                        tags TEXT,
                        power INTEGER,
                        agility INTEGER,
                        strike INTEGER,
                        submission INTEGER,
                        grapple INTEGER,
                        technique INTEGER,
                        division TEXT,
                        gender TEXT,
                        deck_card_number INTEGER,
                        atk_type TEXT,
                        play_order TEXT,
                        synced_at INTEGER NOT NULL
                    )
                """)

                // Create folder_cards junction table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS folder_cards (
                        folder_id TEXT NOT NULL,
                        card_uuid TEXT NOT NULL,
                        quantity INTEGER NOT NULL DEFAULT 1,
                        added_at INTEGER NOT NULL,
                        PRIMARY KEY (folder_id, card_uuid),
                        FOREIGN KEY (folder_id) REFERENCES folders(id) ON DELETE CASCADE,
                        FOREIGN KEY (card_uuid) REFERENCES cards(db_uuid) ON DELETE CASCADE
                    )
                """)

                // Create indices for foreign keys
                database.execSQL("CREATE INDEX IF NOT EXISTS index_folder_cards_folder_id ON folder_cards(folder_id)")
                database.execSQL("CREATE INDEX IF NOT EXISTS index_folder_cards_card_uuid ON folder_cards(card_uuid)")

                // Insert default folders
                val timestamp = System.currentTimeMillis()
                database.execSQL("""
                    INSERT INTO folders (id, name, is_default, display_order, created_at)
                    VALUES
                        ('owned', 'Owned', 1, 0, $timestamp),
                        ('wanted', 'Wanted', 1, 1, $timestamp),
                        ('trade', 'Trade', 1, 2, $timestamp)
                """)

                // Migrate existing user_cards data
                // For cards with quantity_owned > 0, create Card entry and add to Owned folder
                database.execSQL("""
                    INSERT INTO cards (db_uuid, name, card_type, is_banned, synced_at)
                    SELECT
                        card_id,
                        card_name,
                        'MainDeckCard',
                        0,
                        added_timestamp
                    FROM user_cards
                    WHERE quantity_owned > 0 OR quantity_wanted > 0
                """)

                // Add owned cards to Owned folder
                database.execSQL("""
                    INSERT INTO folder_cards (folder_id, card_uuid, quantity, added_at)
                    SELECT
                        'owned',
                        card_id,
                        quantity_owned,
                        added_timestamp
                    FROM user_cards
                    WHERE quantity_owned > 0
                """)

                // Add wanted cards to Wanted folder
                database.execSQL("""
                    INSERT INTO folder_cards (folder_id, card_uuid, quantity, added_at)
                    SELECT
                        'wanted',
                        card_id,
                        quantity_wanted,
                        added_timestamp
                    FROM user_cards
                    WHERE quantity_wanted > 0
                """)
            }
        }

        private val MIGRATION_2_3 = object : Migration(2, 3) {
            override fun migrate(database: SupportSQLiteDatabase) {
                // Create deck_folders table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS deck_folders (
                        id TEXT PRIMARY KEY NOT NULL,
                        name TEXT NOT NULL,
                        is_default INTEGER NOT NULL DEFAULT 0,
                        display_order INTEGER NOT NULL DEFAULT 0
                    )
                """)

                // Create decks table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS decks (
                        id TEXT PRIMARY KEY NOT NULL,
                        folder_id TEXT NOT NULL,
                        name TEXT NOT NULL,
                        spectacle_type TEXT NOT NULL DEFAULT 'VALIANT',
                        created_at INTEGER NOT NULL,
                        modified_at INTEGER NOT NULL,
                        FOREIGN KEY (folder_id) REFERENCES deck_folders(id) ON DELETE CASCADE
                    )
                """)
                database.execSQL("CREATE INDEX IF NOT EXISTS index_decks_folder_id ON decks(folder_id)")

                // Create deck_cards table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS deck_cards (
                        deck_id TEXT NOT NULL,
                        card_uuid TEXT NOT NULL,
                        slot_type TEXT NOT NULL,
                        slot_number INTEGER NOT NULL DEFAULT 0,
                        PRIMARY KEY (deck_id, slot_type, slot_number),
                        FOREIGN KEY (deck_id) REFERENCES decks(id) ON DELETE CASCADE
                    )
                """)
                database.execSQL("CREATE INDEX IF NOT EXISTS index_deck_cards_deck_id ON deck_cards(deck_id)")
                database.execSQL("CREATE INDEX IF NOT EXISTS index_deck_cards_card_uuid ON deck_cards(card_uuid)")

                // Insert default deck folders
                database.execSQL("""
                    INSERT INTO deck_folders (id, name, is_default, display_order)
                    VALUES
                        ('singles', 'Singles', 1, 0),
                        ('tornado', 'Tornado', 1, 1),
                        ('trios', 'Trios', 1, 2),
                        ('tag', 'Tag', 1, 3)
                """)
            }
        }

        private val MIGRATION_3_4 = object : Migration(3, 4) {
            override fun migrate(database: SupportSQLiteDatabase) {
                // Create card_related_finishes table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS card_related_finishes (
                        card_uuid TEXT NOT NULL,
                        finish_uuid TEXT NOT NULL,
                        PRIMARY KEY (card_uuid, finish_uuid),
                        FOREIGN KEY (card_uuid) REFERENCES cards(db_uuid) ON DELETE CASCADE,
                        FOREIGN KEY (finish_uuid) REFERENCES cards(db_uuid) ON DELETE CASCADE
                    )
                """)

                // Create card_related_cards table
                database.execSQL("""
                    CREATE TABLE IF NOT EXISTS card_related_cards (
                        card_uuid TEXT NOT NULL,
                        related_uuid TEXT NOT NULL,
                        PRIMARY KEY (card_uuid, related_uuid),
                        FOREIGN KEY (card_uuid) REFERENCES cards(db_uuid) ON DELETE CASCADE,
                        FOREIGN KEY (related_uuid) REFERENCES cards(db_uuid) ON DELETE CASCADE
                    )
                """)

                // Create indices for foreign keys
                database.execSQL("CREATE INDEX IF NOT EXISTS index_card_related_finishes_card_uuid ON card_related_finishes(card_uuid)")
                database.execSQL("CREATE INDEX IF NOT EXISTS index_card_related_finishes_finish_uuid ON card_related_finishes(finish_uuid)")
                database.execSQL("CREATE INDEX IF NOT EXISTS index_card_related_cards_card_uuid ON card_related_cards(card_uuid)")
                database.execSQL("CREATE INDEX IF NOT EXISTS index_card_related_cards_related_uuid ON card_related_cards(related_uuid)")
            }
        }

        val MIGRATION_4_5 = object : Migration(4, 5) {
            override fun migrate(database: SupportSQLiteDatabase) = upgradeCollectionTo5(database)
        }

        /**
         * A fresh install: the bundled database's collection tables are still v4. This runs on
         * the copied asset before Room checks its schema.
         */
        private val UPGRADE_BUNDLED_DB = object : RoomDatabase.PrepackagedDatabaseCallback() {
            override fun onOpenPrepackagedDatabase(db: SupportSQLiteDatabase) {
                if (!hasColumn(db, "folder_cards", "foil")) upgradeCollectionTo5(db)
            }
        }

        private fun hasColumn(db: SupportSQLiteDatabase, table: String, column: String): Boolean =
            db.query("PRAGMA table_info($table)").use { c ->
                val name = c.getColumnIndexOrThrow("name")
                generateSequence { if (c.moveToNext()) c.getString(name) else null }.any { it == column }
            }

        /** v4 -> v5 collection tables: foil, updated_at, and tombstones. */
        fun upgradeCollectionTo5(database: SupportSQLiteDatabase) {
            database.execSQL("ALTER TABLE folders ADD COLUMN updated_at INTEGER NOT NULL DEFAULT 0")
            database.execSQL("UPDATE folders SET updated_at = created_at")
            database.execSQL("ALTER TABLE folders ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0")

            // folder_cards gains foil and updated_at, and foil joins the primary key,
            // so the table is rebuilt.
            database.execSQL(FOLDER_CARDS_V5.replace("folder_cards", "folder_cards_new"))
            database.execSQL("""
                INSERT INTO folder_cards_new (folder_id, card_uuid, foil, quantity, added_at, updated_at)
                SELECT folder_id, card_uuid, 0, quantity, added_at, added_at FROM folder_cards
            """)
            database.execSQL("DROP TABLE folder_cards")
            database.execSQL("ALTER TABLE folder_cards_new RENAME TO folder_cards")
            database.execSQL("CREATE INDEX IF NOT EXISTS index_folder_cards_folder_id ON folder_cards(folder_id)")
            database.execSQL("CREATE INDEX IF NOT EXISTS index_folder_cards_card_uuid ON folder_cards(card_uuid)")
        }

        /** The v5 folder_cards table, as the FolderCard entity describes it. */
        const val FOLDER_CARDS_V5 = """
            CREATE TABLE IF NOT EXISTS folder_cards (
                folder_id TEXT NOT NULL,
                card_uuid TEXT NOT NULL,
                foil INTEGER NOT NULL DEFAULT 0,
                quantity INTEGER NOT NULL,
                added_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (folder_id, card_uuid, foil),
                FOREIGN KEY (folder_id) REFERENCES folders(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                FOREIGN KEY (card_uuid) REFERENCES cards(db_uuid) ON UPDATE NO ACTION ON DELETE CASCADE
            )
        """

        fun getDatabase(context: Context): UserCardDatabase {
            return INSTANCE ?: synchronized(this) {
                val instance = builder(context, "user_cards.db").build()
                INSTANCE = instance
                instance
            }
        }

        /** How the app opens its database; tests open theirs the same way. */
        fun builder(context: Context, name: String): RoomDatabase.Builder<UserCardDatabase> =
            Room.databaseBuilder(context.applicationContext, UserCardDatabase::class.java, name)
                // Pre-populate with bundled cards + default folders, upgraded to v5 tables
                .createFromAsset("cards_initial.db", UPGRADE_BUNDLED_DB)
                .addMigrations(MIGRATION_1_2, MIGRATION_2_3, MIGRATION_3_4, MIGRATION_4_5)
                // Don't add fallbackToDestructiveMigration() here. With createFromAsset, Room
                // would delete and re-copy the database whenever the main file's header version
                // differs from the current one. That happens during first open and whenever the
                // real version is still in the WAL, wiping user data or crashing with "no such table".
    }
}
