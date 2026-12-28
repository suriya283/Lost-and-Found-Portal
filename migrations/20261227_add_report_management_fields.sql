-- Report-management foundation migration for the verified lost_and_found schema.
-- Run exactly once, manually, after taking and verifying a database backup.
-- Existing reports become active; existing reports have no duplicate link and
-- no pending removal request. This migration does not delete or alter existing rows.

ALTER TABLE `items`
    ADD COLUMN `lifecycle_status` ENUM('active', 'resolved', 'duplicate', 'removed') NULL DEFAULT NULL AFTER `approval_status`,
    ADD COLUMN `duplicate_of_item_id` INT NULL DEFAULT NULL AFTER `lifecycle_status`,
    ADD COLUMN `removal_request_status` ENUM('none', 'pending', 'approved', 'rejected') NULL DEFAULT NULL AFTER `duplicate_of_item_id`;

-- Backfill every pre-existing report before enforcing non-null defaults.
UPDATE `items`
SET `lifecycle_status` = 'active'
WHERE `lifecycle_status` IS NULL;

UPDATE `items`
SET `removal_request_status` = 'none'
WHERE `removal_request_status` IS NULL;

-- Duplicate links remain NULL until an administrator explicitly marks one.
ALTER TABLE `items`
    MODIFY COLUMN `lifecycle_status` ENUM('active', 'resolved', 'duplicate', 'removed') NOT NULL DEFAULT 'active',
    MODIFY COLUMN `duplicate_of_item_id` INT NULL DEFAULT NULL,
    MODIFY COLUMN `removal_request_status` ENUM('none', 'pending', 'approved', 'rejected') NOT NULL DEFAULT 'none',
    ADD KEY `idx_items_duplicate_of_item_id` (`duplicate_of_item_id`),
    ADD CONSTRAINT `fk_items_duplicate_of_item_id`
        FOREIGN KEY (`duplicate_of_item_id`) REFERENCES `items` (`id`);

