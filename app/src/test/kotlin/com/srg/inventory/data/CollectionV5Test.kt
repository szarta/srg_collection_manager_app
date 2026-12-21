package com.srg.inventory.data

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.sqlite.db.SupportSQLiteDatabase
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File

/**
 * Room v5 (foil, updated_at, tombstones): an upgraded v4 install and a fresh install
 * must both end with the tables the entities describe, and keep the collection.
 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class CollectionV5Test {
    private val context: Context = ApplicationProvider.getApplicationContext()
    private val opened = mutableListOf<UserCardDatabase>()

    @After
    fun close() = opened.forEach { it.close() }

    private fun open(name: String) = UserCardDatabase.builder(context, name)
        .allowMainThreadQueries().build().also { opened += it }

    /**
     * A v4 install with a collection. user_cards_v4.db is the database the v4 app (commit
     * 01fcb28) wrote on a fresh install, cut down to 50 cards.
     */
    private fun makeV4(name: String): Pair<String, String> {
        val file = context.getDatabasePath(name)
        file.parentFile!!.mkdirs()
        javaClass.classLoader!!.getResourceAsStream("user_cards_v4.db").use { input -> file.outputStream().use { input.copyTo(it) } }
        val db = SQLiteDatabase.openDatabase(file.path, null, SQLiteDatabase.OPEN_READWRITE)
        val uuids = db.rawQuery("SELECT db_uuid FROM cards ORDER BY db_uuid LIMIT 2", null).use { c ->
            c.moveToFirst(); val a = c.getString(0); c.moveToNext(); a to c.getString(0)
        }
        db.execSQL("INSERT INTO folders (id, name, is_default, display_order, created_at) VALUES ('custom-1', 'Binder', 0, 3, 1000)")
        db.execSQL("INSERT INTO folder_cards (folder_id, card_uuid, quantity, added_at) VALUES ('owned', '${uuids.first}', 3, 2000)")
        db.execSQL("INSERT INTO folder_cards (folder_id, card_uuid, quantity, added_at) VALUES ('custom-1', '${uuids.second}', 1, 3000)")
        db.close()
        return uuids
    }

    @Test
    fun upgradeKeepsTheCollection() = runBlocking {
        val (a, _) = makeV4("upgrade.db")
        val db = open("upgrade.db")  // Room runs 4 -> 5 and checks the schema against the entities
        val sql = db.openHelper.writableDatabase
        sql.query("SELECT foil, quantity, added_at, updated_at FROM folder_cards WHERE card_uuid = '$a'").use {
            assertTrue(it.moveToFirst())
            assertEquals(0, it.getInt(0)); assertEquals(3, it.getInt(1))
            assertEquals(2000L, it.getLong(2)); assertEquals(2000L, it.getLong(3))
        }
        assertEquals(1000L, db.folderDao().getFolderById("custom-1")!!.updatedAt)
        assertEquals(1, db.folderCardDao().getCardCountInFolder("custom-1").first())
        assertEquals(3, db.folderCardDao().getCardInFolder("owned", a)!!.quantity)
    }

    @Test
    fun removalsAndFolderDeletesLeaveTombstones() = runBlocking {
        val (a, b) = makeV4("tombstones.db")
        val db = open("tombstones.db")
        val repo = CollectionRepository(db.folderDao(), db.cardDao(), db.folderCardDao())

        repo.removeCardFromFolder("owned", a)
        assertFalse(repo.isCardInFolder("owned", a))
        assertEquals(0, repo.getQuantityInFolder("owned", a))  // the row stays, at 0
        assertEquals(0, db.folderCardDao().getCardsWithQuantitiesInFolder("owned").first().count { it.card.dbUuid == a })

        repo.addCardToFolder("owned", a, 2)  // re-adding revives the tombstone
        assertEquals(2, repo.getQuantityInFolder("owned", a))

        repo.deleteFolder(db.folderDao().getFolderById("custom-1")!!)
        assertNull(db.folderDao().getFolderById("custom-1"))
        assertTrue(db.folderDao().getAllFoldersList().none { it.id == "custom-1" })
        db.openHelper.writableDatabase.query("SELECT deleted FROM folders WHERE id = 'custom-1'").use {
            assertTrue(it.moveToFirst()); assertEquals(1, it.getInt(0))
        }
        db.openHelper.writableDatabase.query("SELECT quantity FROM folder_cards WHERE folder_id = 'custom-1' AND card_uuid = '$b'").use {
            assertTrue(it.moveToFirst()); assertEquals(0, it.getInt(0))
        }
    }

    @Test
    fun foilIsItsOwnRow() = runBlocking {
        val (a, _) = makeV4("foil.db")
        val db = open("foil.db")
        db.folderCardDao().insertFolderCard(FolderCard(folderId = "owned", cardUuid = a, foil = true, quantity = 2))
        assertEquals(3, db.folderCardDao().getQuantityInFolder("owned", a))  // non-foil unchanged
        assertEquals(5, db.folderCardDao().getCardInFolder("owned", a)!!.quantity)  // shown together
        assertEquals(1, db.folderCardDao().getCardsWithQuantitiesInFolder("owned").first().count { it.card.dbUuid == a })
    }

    @Test
    fun freshInstallHasTheSameTablesAsAnUpgrade() = runBlocking {
        makeV4("compare.db")
        val upgraded = open("compare.db").openHelper.writableDatabase
        val fresh = open("fresh.db")  // copies the bundled asset and takes Room's create path
        val freshSql = fresh.openHelper.writableDatabase
        for (table in listOf("folders", "folder_cards")) {
            assertEquals(table, shape(upgraded, table), shape(freshSql, table))
        }
        // and the DAOs work on it
        val card = fresh.cardDao().getAllCards().first().first().dbUuid
        val repo = CollectionRepository(fresh.folderDao(), fresh.cardDao(), fresh.folderCardDao())
        repo.addCardToFolder("owned", card, 1)
        assertNotNull(fresh.folderCardDao().getCardInFolder("owned", card))
        assertEquals(3, fresh.folderDao().getAllFoldersList().count { it.isDefault })
    }

    /** Columns (name, type, not null, pk), foreign keys and indexes of a table. */
    private fun shape(db: SupportSQLiteDatabase, table: String): String {
        fun rows(sql: String, cols: List<String>) = db.query(sql).use { c ->
            buildList { while (c.moveToNext()) add(cols.joinToString("|") { c.getString(c.getColumnIndexOrThrow(it)) ?: "" }) }
        }.sorted()
        val columns = rows("PRAGMA table_info($table)", listOf("name", "type", "notnull", "pk"))
        val fks = rows("PRAGMA foreign_key_list($table)", listOf("table", "from", "to", "on_delete"))
        val indexes = rows("PRAGMA index_list($table)", listOf("name", "unique")).filter { !it.startsWith("sqlite_autoindex") }
        return "$columns\n$fks\n$indexes"
    }
}
