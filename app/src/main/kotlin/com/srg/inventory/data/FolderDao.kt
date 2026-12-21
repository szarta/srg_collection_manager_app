package com.srg.inventory.data

import androidx.room.*
import kotlinx.coroutines.flow.Flow

/**
 * DAO for managing collection folders.
 *
 * A deleted folder stays as a tombstone (deleted = 1) so the delete can sync;
 * every query here skips tombstones.
 */
@Dao
interface FolderDao {

    @Query("SELECT * FROM folders WHERE deleted = 0 ORDER BY display_order ASC, created_at ASC")
    fun getAllFolders(): Flow<List<Folder>>

    @Query("SELECT * FROM folders WHERE deleted = 0 ORDER BY display_order ASC, created_at ASC")
    suspend fun getAllFoldersList(): List<Folder>

    @Query("SELECT * FROM folders WHERE is_default = 1 AND deleted = 0 ORDER BY display_order ASC")
    fun getDefaultFolders(): Flow<List<Folder>>

    @Query("SELECT * FROM folders WHERE is_default = 0 AND deleted = 0 ORDER BY display_order ASC")
    fun getCustomFolders(): Flow<List<Folder>>

    @Query("SELECT * FROM folders WHERE id = :folderId AND deleted = 0")
    suspend fun getFolderById(folderId: String): Folder?

    @Query("SELECT * FROM folders WHERE name = :name AND deleted = 0 LIMIT 1")
    suspend fun getFolderByName(name: String): Folder?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertFolder(folder: Folder)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertFolders(folders: List<Folder>)

    @Update
    suspend fun updateFolder(folder: Folder)

    /** Delete a folder: mark it and its cards removed, keeping the rows for sync. */
    @Transaction
    suspend fun deleteFolder(folder: Folder) = deleteFolderById(folder.id)

    @Transaction
    suspend fun deleteFolderById(folderId: String, now: Long = System.currentTimeMillis()) {
        markFolderDeleted(folderId, now)
        clearFolderCards(folderId, now)
    }

    @Query("UPDATE folders SET deleted = 1, updated_at = :now WHERE id = :folderId")
    suspend fun markFolderDeleted(folderId: String, now: Long)

    @Query("UPDATE folder_cards SET quantity = 0, updated_at = :now WHERE folder_id = :folderId AND quantity > 0")
    suspend fun clearFolderCards(folderId: String, now: Long)

    @Query("SELECT COUNT(*) FROM folders WHERE is_default = 0 AND deleted = 0")
    suspend fun getCustomFolderCount(): Int
}
