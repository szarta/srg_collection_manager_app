package com.srg.inventory.data

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

/**
 * Junction table representing many-to-many relationship between folders and cards
 * A card can exist in multiple folders with different quantities
 */
@Entity(
    tableName = "folder_cards",
    primaryKeys = ["folder_id", "card_uuid", "foil"],
    foreignKeys = [
        ForeignKey(
            entity = Folder::class,
            parentColumns = ["id"],
            childColumns = ["folder_id"],
            onDelete = ForeignKey.CASCADE
        ),
        ForeignKey(
            entity = Card::class,
            parentColumns = ["db_uuid"],
            childColumns = ["card_uuid"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [
        Index(value = ["folder_id"]),
        Index(value = ["card_uuid"])
    ]
)
data class FolderCard(
    @ColumnInfo(name = "folder_id")
    val folderId: String,

    @ColumnInfo(name = "card_uuid")
    val cardUuid: String,

    // Foil copies are their own row; foil never gets its own db_uuid.
    @ColumnInfo(name = "foil")
    val foil: Boolean = false,

    // 0 means removed: the row stays as a tombstone so the removal can sync.
    @ColumnInfo(name = "quantity")
    val quantity: Int = 1,

    @ColumnInfo(name = "added_at")
    val addedAt: Long = System.currentTimeMillis(),

    // When the count last changed; sync compares it (last writer wins).
    @ColumnInfo(name = "updated_at")
    val updatedAt: Long = System.currentTimeMillis()
)
