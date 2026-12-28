-- Stage 4 migration: add the removal-request reason to the existing items table.
-- Run manually, exactly once, after backing up the database.
-- This migration does not change report data or status values.

ALTER TABLE `items`
    ADD COLUMN `removal_request_reason` TEXT NULL DEFAULT NULL
    AFTER `removal_request_status`;


