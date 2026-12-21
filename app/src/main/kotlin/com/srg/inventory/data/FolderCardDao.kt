package com.srg.inventory.data

import androidx.room.*
import kotlinx.coroutines.flow.Flow

/**
 * DAO for managing many-to-many relationship between folders and cards.
 *
 * A row is (folder, card, foil). Removing a card sets its quantity to 0 instead of
 * deleting the row, so the removal can sync; every read here skips zero rows.
 * Screens that don't show foil yet read a card's count summed over foil and non-foil,
 * and write the non-foil row.
 */
@Dao
interface FolderCardDao {

    // Get all cards in a specific folder
    @Query("""
        SELECT c.* FROM cards c
        WHERE c.db_uuid IN (
            SELECT card_uuid FROM folder_cards WHERE folder_id = :folderId AND quantity > 0
        )
        ORDER BY c.name ASC
    """)
    fun getCardsInFolder(folderId: String): Flow<List<Card>>

    // Get all folders containing a specific card
    @Query("""
        SELECT f.* FROM folders f
        WHERE f.deleted = 0 AND f.id IN (
            SELECT folder_id FROM folder_cards WHERE card_uuid = :cardUuid AND quantity > 0
        )
        ORDER BY f.display_order ASC
    """)
    fun getFoldersForCard(cardUuid: String): Flow<List<Folder>>

    // Get card with quantity (foil and non-foil together) in specific folder
    @Query("""
        SELECT c.*, SUM(fc.quantity) AS quantity, MIN(fc.added_at) AS added_at FROM cards c
        INNER JOIN folder_cards fc ON c.db_uuid = fc.card_uuid
        WHERE fc.folder_id = :folderId AND fc.card_uuid = :cardUuid AND fc.quantity > 0
        GROUP BY c.db_uuid
    """)
    suspend fun getCardInFolder(folderId: String, cardUuid: String): CardWithQuantity?

    // Get all cards with quantities (foil and non-foil together) for a folder
    @Query("""
        SELECT c.*, SUM(fc.quantity) AS quantity, MIN(fc.added_at) AS added_at FROM cards c
        INNER JOIN folder_cards fc ON c.db_uuid = fc.card_uuid
        WHERE fc.folder_id = :folderId AND fc.quantity > 0
        GROUP BY c.db_uuid
        ORDER BY c.name ASC
    """)
    fun getCardsWithQuantitiesInFolder(folderId: String): Flow<List<CardWithQuantity>>

    // Count distinct cards in folder
    @Query("SELECT COUNT(DISTINCT card_uuid) FROM folder_cards WHERE folder_id = :folderId AND quantity > 0")
    fun getCardCountInFolder(folderId: String): Flow<Int>

    // Check if card exists in folder
    @Query("SELECT COUNT(*) > 0 FROM folder_cards WHERE folder_id = :folderId AND card_uuid = :cardUuid AND quantity > 0")
    suspend fun isCardInFolder(folderId: String, cardUuid: String): Boolean

    // Quantity of the non-foil copies of a card in a folder (null when there is no row)
    @Query("SELECT quantity FROM folder_cards WHERE folder_id = :folderId AND card_uuid = :cardUuid AND foil = 0")
    suspend fun getQuantityInFolder(folderId: String, cardUuid: String): Int?

    // Add card to folder
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertFolderCard(folderCard: FolderCard)

    // Add multiple cards to folder
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertFolderCards(folderCards: List<FolderCard>)

    // Set the non-foil quantity
    @Query("UPDATE folder_cards SET quantity = :quantity, updated_at = :now WHERE folder_id = :folderId AND card_uuid = :cardUuid AND foil = 0")
    suspend fun updateQuantity(folderId: String, cardUuid: String, quantity: Int, now: Long = System.currentTimeMillis())

    // Remove card (foil and non-foil) from folder, keeping tombstones
    @Query("UPDATE folder_cards SET quantity = 0, updated_at = :now WHERE folder_id = :folderId AND card_uuid = :cardUuid AND quantity > 0")
    suspend fun removeCardFromFolder(folderId: String, cardUuid: String, now: Long = System.currentTimeMillis())

    // Remove all cards from folder, keeping tombstones
    @Query("UPDATE folder_cards SET quantity = 0, updated_at = :now WHERE folder_id = :folderId AND quantity > 0")
    suspend fun removeAllCardsFromFolder(folderId: String, now: Long = System.currentTimeMillis())

    // Remove card from all folders, keeping tombstones
    @Query("UPDATE folder_cards SET quantity = 0, updated_at = :now WHERE card_uuid = :cardUuid AND quantity > 0")
    suspend fun removeCardFromAllFolders(cardUuid: String, now: Long = System.currentTimeMillis())

    // Remove one row (keeps a tombstone)
    suspend fun deleteFolderCard(folderCard: FolderCard) =
        insertFolderCard(folderCard.copy(quantity = 0, updatedAt = System.currentTimeMillis()))
}

/**
 * Data class representing a card with its quantity in a folder
 */
data class CardWithQuantity(
    @Embedded val card: Card,
    val quantity: Int,
    @ColumnInfo(name = "added_at") val addedAt: Long
)
