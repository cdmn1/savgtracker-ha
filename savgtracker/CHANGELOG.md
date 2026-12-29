# Changelog

## [0.1.62] - 2026-12-29

### Changed
- Make the collection search recognize a leading `#` as an Item ID lookup. For example, searching `#123` finds the item whose Item ID is 123; ordinary title, alias, product-code and barcode searches remain unchanged.
- Added regression coverage for exact Item ID lookup, ordinary text search and invalid `#` queries.

### Data and upgrade notes
- Search behavior only. No database migration or collection reset; all existing collection data and relationships are preserved.

## [0.1.61] - 2026-12-29

### Added
- Added **Bundle** as a third item relationship type alongside Duplicate and Variant. Bundles can be linked to a main collection item and are identified as “Bundle of” on the item profile and in the linked-items list.
- Added a forward-only PostgreSQL enum migration; existing Duplicate and Variant relationships remain unchanged.

### Data and upgrade notes
- Additive relationship type only. No collection reset or data rewrite; existing entries, relationships, artwork, backups, taxonomy and audit history are preserved.

## [0.1.60] - 2026-12-28

### Fixed
- Prevent external VGCollect cover-art connection timeouts and other HTTP download failures from aborting collection imports with an Internal Server Error. The game is now saved normally when its optional cover image cannot be downloaded; the artwork can be added later.

### Data and upgrade notes
- Import resilience fix only. No database migration or collection reset; existing collection records, artwork, backups, taxonomy and audit history are preserved.

## [0.1.59] - 2026-12-21

### Fixed
- Preserve barcode-audit attribution when the scanner's JavaScript opens a matching item directly. Unique matches and manually selected matches now open the audit profile with the barcode source marker, so **Record audit today** stores **Audited via barcode scan** in the audit history.
- Added regression checks for both scanner navigation paths and the source marker.

### Data and upgrade notes
- Audit attribution fix only. No database migration or collection reset; existing collection records and audit history are preserved.

## [0.1.58] - 2026-12-20

### Changed
- When a single matching item is opened from barcode-assisted auditing, the **Record audit today** action automatically records the audit note **Audited via barcode scan**. Manual audits remain unchanged.

### Data and upgrade notes
- Audit attribution only. No database migration or collection reset; existing collection records and audit history are preserved.


## [0.1.57] - 2026-12-19

### Changed
- After confirming a VGCollect release link, open the **Refresh VGCollect data** review screen immediately instead of returning to the collection profile. Apply the same navigation when the selected release is already linked to the item.

### Data and upgrade notes
- Navigation and review-flow change only. No database migration or collection reset; existing collection data and VGCollect associations are preserved.

## [0.1.56] - 2026-12-18

### Changed
- Move the VGCollect link, refresh, replace and remove controls to the bottom of the Item details panel, below the description, comments and linked-release information. Keep the existing fetch progress indicators and association actions unchanged.

### Data and upgrade notes
- Presentation-only change. No database migration or collection reset; all collection data and VGCollect associations are preserved.

## [0.1.55] - 2026-12-17

### Fixed
- Correct the **Game completeness by system** table so the Games column displays the total software games for each system, followed by the matching Complete, Missing manual, Missing media, Missing box and Not assessed values.
- Restore the missing Games drilldown link and keep each completeness count linked to its own matching filter.

### Data and upgrade notes
- Statistics display and navigation fix only. No database migration or collection reset; all existing collection data is preserved.

## [0.1.54] - 2026-12-16

### Changed
- Simplify **Game completeness by system - OBI** to show only OBI present and Missing OBI counts. OBI values set to N/A or left unset are excluded from the report; no total-games or not-assessed count is displayed.


## [0.1.53] - 2026-12-16

### Added
- Add a separate **Game completeness by system - OBI** report for software games, showing OBI present, missing OBI and not assessed counts by system.
- Make each OBI status count open the corresponding system-filtered collection list. The report evaluates only the OBI field; Box, Manual, Media and other contents do not affect its totals.

### Data and upgrade notes
- No database migration or collection reset. Existing collection data is preserved.


## [0.1.52] - 2026-12-15

### Changed
- Sort the **Games per system and region** statistics alphabetically by system, then alphabetically by region within each system. Game counts remain displayed but no longer determine the row order.

### Data and upgrade notes
- No database migration or collection reset. Existing collection data is preserved.

## [0.1.51] - 2026-12-15

### Fixed
- Add the animated progress indicator and disabled/loading state to **Refresh VGCollect data**, matching the Add by link and Link to VGCollect workflows.
- Allow an existing VGCollect association to be replaced after reviewing the fetched replacement release, or removed without deleting the collection item or personal data.

### Data and upgrade notes
- No database migration or collection reset. Existing collection data is preserved.

## [0.1.50] - 2026-12-15

### Fixed
- Add the animated VGCollect fetch indicator and disabled/loading button state to **Link to VGCollect → Find VGCollect release**, matching the Add by link workflow.
- Increase the shared VGCollect page-fetch timeout from 30 to 90 seconds (15-second connection timeout), so both Add by link and linking an existing item can wait longer for slow VGCollect responses.
- Update progress messaging and regression tests for both workflows.

### Data and upgrade notes
- No database migration or collection reset. Existing collection entries, source links, artwork, backups and taxonomy are preserved.

## [0.1.49] - 2026-12-15

### Added
- Replace the all-time average purchase price statistic with separate current-year and previous-year average spending per software game, including the percentage increase or decrease between the two years.
- Make each yearly average clickable to show the priced games included in its calculation.

### Calculation notes
- Averages include only software games with both a recorded purchase date in the relevant year and a recorded purchase price. The comparison is unavailable if either year has no priced games or the previous-year average is zero.
- No database migration or collection reset; all existing collection data is preserved.

## [0.1.48] - 2026-12-15

### Fixed
- Delete the previous VGCollect cached image file when a metadata refresh replaces its artwork, and clean up a newly downloaded file if the database update fails.
- Verify that removing artwork deletes the corresponding file from the persistent artwork folder, not only its database reference.

### Data and upgrade notes
- No database migration or collection reset. Existing collection records, source links and artwork are preserved; only obsolete cache files are removed when their artwork is replaced or removed.

## [0.1.47] - 2026-12-15

### Fixed
- Enforced one active cover artwork per collection item. Uploading manual artwork replaces the existing VGCollect or manual cover; Remove artwork deletes the active cover regardless of source.
- The item detail page displays only one selected artwork, preferring manual artwork if legacy duplicate assets exist. VGCollect refresh no longer creates a second cover alongside a manually selected image.
- Clean up replaced/removed cached artwork files and added regression coverage for replacing and removing both VGCollect and manual covers.

### Data and upgrade notes
- No database migration or collection reset. Existing collection records, VGCollect source links, personal data and taxonomy are preserved; legacy duplicate cover rows are resolved by the single-artwork actions.

## [0.1.46] - 2026-12-14

### Added
- Make the overall software game total in the Stats section clickable, opening the full software-only collection list.

### Data and upgrade notes
- Navigation-only change. No database migration or collection reset; all collection data is preserved.

## [0.1.45] - 2026-12-14

### Added
- Make every Stats figure and category interactive. Selecting a spending period, system/region total, completeness count, audit status or PriceCharting status opens the collection with the matching filters applied.
- Add filtered-collection context and preserve Stats filters when searching within a drill-down result.
- Add software-only drill-downs for acquisition periods and average-spend entries, while keeping audit and PriceCharting drill-downs inclusive of all physical collection items.

### Data and upgrade notes
- Navigation and filtering changes only. No database migration or collection reset; all collection entries, purchase data, contents, audit history, artwork, backups and taxonomy are preserved.

## [0.1.44] - 2026-12-13

### Added
- Add a dedicated Stats section with EUR acquisition spending and game acquisition totals for the current/previous month and year, plus average recorded spend per game.
- Add software-only game totals by system and by system/region, excluding all hardware and peripherals.
- Add system-grouped game completeness reports for complete copies and explicit missing Manual, Media and Box statuses, with unassessed entries separated.
- Add physical-collection audit statistics for never audited, audited within five years, and overdue by more than five years.
- Add PriceCharting tracking totals for Yes, No and N/A.
- Extend the simplified barcode audit profile to show the condition, applicable physical contents, condition notes, vendor comments and item comments when present.
- Move the spreadsheet migration action from collection/import entry points into the Backups section.

### Changed
- Treat all recorded purchase prices as EUR. Remove the currency input from add/edit forms, show prices with the EUR symbol, and apply EUR to new form, API and spreadsheet-import records. Existing collection values and database structure are preserved.

### Statistics definitions
- Acquisition and spending periods use the recorded purchase date. Average spend uses software entries with a recorded purchase price.
- System, region and completeness reports count software copies only. Audit and PriceCharting totals cover all physical collection items.
- “Audited within five years” includes the five-year cutoff date; older records are overdue.

### Data and upgrade notes
- No database migration or collection reset. Existing collection entries, audit history, artwork, backups and taxonomy are preserved.


## [0.1.43] - 2026-12-13

### Added
- Add a dedicated Audits section with collection audit statistics, recently audited physical copies, and a direct barcode-scan-to-audit action.
- Add a simplified audit profile for a single barcode match, showing the individual copy, system/region, barcode, last audit date and a prominent “Record audit today” action.
- Route unique barcode matches to the audit profile when scanning in audit mode; multiple matches retain a chooser linking to each copy's audit profile, while no matches retain the existing not-found screen.
- Keep the audit action limited to recording today's audit date and an audit-history event. It does not modify condition, contents or personal item details.

### Data and upgrade notes
- Reuses the existing per-copy audit date and audit history. No database migration or collection reset; all collection data is preserved.


## [0.1.42] - 2026-12-13

### Fixed
- Sort the homepage's Latest Additions by each item's actual creation timestamp, newest first, instead of the user-editable collection item number.
- Added regression coverage proving a recently created low-numbered item appears ahead of an older high-numbered item.

### Data and upgrade notes
- Homepage ordering fix only. No database migration or collection reset; all collection data is preserved.


## [0.1.41] - 2026-12-13

### Changed
- When a barcode search returns exactly one physical collection match, automatically open that item's record. Multiple matches continue to show the existing chooser, and no matches continue to show the existing not-found/add-item screen.
- Apply the same single-match behaviour to native scanner, browser camera and manual barcode searches.

### Data and upgrade notes
- Barcode navigation improvement only. No database migration or collection reset; all collection data is preserved.


## [0.1.40] - 2026-12-13

### Fixed
- Version and refresh the barcode bridge injected into the top-level Home Assistant page. The parent page can remain alive across add-on upgrades, so the previous unversioned ready flag could keep running stale JavaScript and silently ignore the updated scanner implementation.
- Add cache-busting to the injected bridge URL, verify the expected bridge version is active before sending a scan request, and replace the previous bridge listener cleanly on subsequent updates.
- Preserve Android-compatible 32-bit message IDs and existing barcode result/close handling.

### Data and upgrade notes
- Barcode bridge refresh only. No database migration or collection reset; all collection data is preserved.


## [0.1.39] - 2026-12-13

### Fixed
- Correct Android Companion barcode scanner launch and close messages to use signed 32-bit integer IDs. The previous `Date.now()` IDs exceeded Kotlin's `Int` range, causing Android to reject the incoming message before opening the scanner; the same invalid ID also affected scanner close.
- Added a regression test ensuring both native barcode commands use bounded integer IDs and never use timestamp IDs.

### Data and upgrade notes
- Barcode bridge fix only. No database migration or collection reset; all collection data is preserved.


## [0.1.38] - 2026-12-13

### Fixed
- Restore the exact top-level Home Assistant message-event launch path used by the scanner integration that was confirmed working in 0.1.28. Remove the later cross-frame launch-helper refactor and invoke the Companion external-bus API directly inside the original parent-window message handler.
- Retain the confirmed Android result-envelope parsing fix and the required identifier on the scanner-close command.
- Strengthen regression checks to ensure the original main-frame event-handler launch path is retained.

### Data and upgrade notes
- Barcode bridge recovery only. No database migration or collection reset; all collection data is preserved.


## [0.1.37] - 2026-12-13

### Fixed
- Remove the unproven Collection-page native-launch interception that could swallow the tap without opening the scanner.
- Restore the normal Collection-page link to the barcode scanner page. That page automatically launches the Home Assistant Companion scanner as soon as it loads, so no second button press is required; browser-camera and manual-entry fallbacks remain available.
- Add regression tests for normal navigation and automatic native launch on the scanner page.

### Data and upgrade notes
- Barcode launch recovery only. No database migration or collection reset; all existing collection data is preserved.


## [0.1.36] - 2026-12-13

### Fixed
- Route Collection-page native barcode requests through the top-level Home Assistant window's message handler, matching the proven scanner-page integration. The previous direct cross-frame function call could be rejected by Android's origin-aware Companion bridge because the request did not originate from the main WebView frame.
- Preserve the browser/manual scanner page as a fallback if the native bridge reports that it cannot start.
- Added regression coverage for the main-frame message path and fallback.

### Data and upgrade notes
- Barcode launch fix only. No database migration or collection reset; all existing collection data is preserved.


## [0.1.35] - 2026-12-13

### Fixed
- Keep the Collection page Scan barcode link clickable while the Home Assistant native scanner bridge is preloading. The previous readiness gate disabled pointer interaction, which could make the button appear completely unresponsive.
- Preserve the scanner-page navigation fallback whenever the native bridge is not ready or cannot start; use direct native launch only when the bridge is confirmed ready.
- Added regression coverage to ensure bridge loading can never disable the collection scan action.

### Data and upgrade notes
- Barcode launch recovery only. No database migration or collection reset; all existing collection data is preserved.

## [0.1.32] - 2026-12-12

### Fixed
- Restore the collection-page Scan barcode control as a real navigation link, so it remains usable even if JavaScript or the Home Assistant Companion bridge fails to load.
- Launch the native scanner directly when the top-level Home Assistant bridge is ready; otherwise fall back to the barcode scanner page instead of leaving a disabled or inert button.
- Keep scan-result and cancellation feedback on the collection page.

### Data and upgrade notes
- Barcode launch reliability fix only. No database migration or collection reset; all existing collection data is preserved.


## [0.1.31] - 2026-12-12

### Fixed
- Make the collection page Scan barcode button launch the Home Assistant Companion native scanner directly from the original button press, instead of navigating to an intermediate scanning page.
- Prepare the Home Assistant barcode bridge before enabling the button, invoke the native scan synchronously during the click to preserve Android user activation, and navigate to barcode results only after a successful scan.
- Prevent the results page from immediately launching a second scan.
- Added regression coverage for the direct-launch button and result navigation.

### Data and upgrade notes
- Barcode launch-flow fix only. No database migration or collection reset; all existing collection data is preserved.


## [0.1.30] - 2026-12-12

### Fixed
- Added the required message identifier to the Home Assistant Android Companion external-bus `bar_code/close` command. The previous command omitted this mandatory field, so the app could ignore the close request even after a barcode result had been received.
- Added a regression test for the complete close-message shape.

### Data and upgrade notes
- Barcode bridge fix only. No database migration or collection reset; all existing collection data is preserved.


## [0.1.29] - 2026-12-12

### Fixed
- Correctly read the Android Companion external-bus command envelope: `type` identifies the message as a command, while `command` contains `bar_code/scan_result` or `bar_code/aborted`. Previously the bridge could mistake the generic envelope type for the barcode command, preventing immediate result handling and scanner dismissal.
- Close the native scanner after forwarding a detected barcode, then show the collection search feedback and matching/no-match result.

### Data and upgrade notes
- Scanner bridge fix only. No database migration or collection reset; barcode searches remain read-only and existing collection data is preserved.


## [0.1.28] - 2026-12-12

### Fixed
- Automatically send Home Assistant's documented `bar_code/close` command as soon as a native scan result is received. The Companion app intentionally leaves its scanner open after detection so callers can decide whether to continue scanning; SAVG Tracker uses one barcode per scan and now dismisses the camera immediately.
- The detected barcode is relayed to the collection search as before, which displays a searching status followed by matching copies or the no-match/add-item action.

### Data and upgrade notes
- Scanner interaction fix only. No database migration or collection reset; barcode searches remain read-only and existing collection data is preserved.


## [0.1.27] - 2026-12-12

### Fixed
- Corrected the Android Companion native barcode result relay to recognize the documented `bar_code/scan_result` and `bar_code/aborted` message types delivered by Home Assistant, instead of only looking for an obsolete `command` field.
- Added a message identifier to native scan requests and retained compatibility with the earlier result shape.
- Hid the unused browser video preview until the browser-camera fallback is started, removing its empty video/play placeholder from the native-scanner screen.
- Clarified that the Home Assistant native scanner detects barcodes automatically; a separate capture button is not part of its native scanning interface.

### Data and upgrade notes
- Scanner and presentation fix only. No database migration or collection reset; scanning remains read-only and existing collection data is preserved.


## [0.1.26] - 2026-12-12

### Changed
- Added an attempt to use the Home Assistant Android Companion app native barcode scanner from the SAVG Tracker Ingress page, relaying scan results into the collection search while preserving the Home Assistant external-bus handler.
- Retained browser camera scanning for secure contexts and manual barcode entry as fallbacks.
- Added a clear timeout/fallback message if the native app does not return a scan result to the Ingress page.

### Data and upgrade notes
- No database migration or collection reset. Barcode scanning remains read-only; existing collection records and audit history are unchanged.


## [0.1.25] - 2026-12-12

### Added
- Added a phone-friendly barcode scanner using the browser's native camera barcode detection for EAN-13, EAN-8, UPC-A and UPC-E where supported.
- Added manual barcode search as a fallback, shows every matching physical copy/variant, and offers a new-item form with the scanned barcode prefilled when no match exists.
- Added camera start/stop, rear/front camera switching and a torch control when the device/browser exposes those capabilities. The camera stops after a successful scan; scanning never changes collection records.
- Added descriptive help text to each Taxonomy Manager category, explaining regions, system hierarchy, media formats and item types.

### Data and upgrade notes
- No database migration or collection reset. Barcode scanning is read-only; a new entry is created only after the user explicitly saves the prefilled form. Existing collection records, relationships, audit history, artwork, backups and taxonomy are preserved.
- The scanner searches only the local SAVG Tracker database; it does not call an external barcode catalogue or pricing service.



## [0.1.24] - 2026-12-12

### Fixed
- Corrected VGCollect publisher extraction to recognize the actual visible field label, "Publisher(s)", while retaining support for "Publisher" and structured metadata fallbacks.
- Added regression coverage using the exact plural label and confirmed the publisher value appears in both initial import and refresh review.

### Data and upgrade notes
- Import parser fix only. No database migration or collection reset; existing collection data and manually entered publisher values are preserved.

## [0.1.23] - 2026-12-12

### Fixed
- Added Genre to the initial VGCollect import review form and saved the confirmed value to the new collection entry, matching the existing refresh workflow.
- Added a regression test covering genre from preview through confirmation and the saved item details.

### Data and upgrade notes
- Import mapping and form fix only. No database migration or collection reset; existing collection data is preserved.

## [0.1.22] - 2026-12-12

### Fixed
- Fixed VGCollect publisher extraction by reading the visible Publisher field from item-page metadata, with Schema.org publisher/brand data retained as fallback.
- Added regression tests for pages where Publisher is available only in the visible details table and where it differs from the generic JSON-LD brand.

### Data and upgrade notes
- Import/refresh parser fix only. No database migration or collection reset; existing publisher values and all collection data are preserved.

## [0.1.21] - 2026-12-10

### Changed
- Standardized displayed purchase, last-audited and audit-history dates to `YYYY-MM-DD`.
- Simplified the VGCollect refresh review with green MATCH indicators and read-only fetched values, removing redundant comparison lines and manual input boxes.

## [0.1.20] - 2026-12-10

### Changed
- Show artwork upload controls in the main Item details panel only when no cover image is attached. Move upload, replacement, and manual-artwork removal controls into Edit item details.

## [0.1.19] - 2026-12-10

### Changed
- Removed the Developer field from item creation, editing, details, API responses, and VGCollect import/refresh. Existing stored database values are retained but no longer displayed or updated.

## [0.1.18] - 2026-12-10

### Added
- Added per-item manual cover artwork uploads from the item details page, supporting JPEG, PNG, WebP and GIF images up to 8 MB.
- Manually uploaded artwork takes priority over VGCollect artwork, can be replaced or removed, and is stored in the persistent add-on artwork folder.
- VGCollect artwork refreshes update only the VGCollect-sourced asset, preserving a manually uploaded cover.

### Safety and data
- Uploaded image formats are checked by file signature rather than trusting the supplied filename or browser MIME type.
- No database migration or collection reset. Existing collection records, VGCollect source links, artwork, backups and taxonomy are preserved.

## [0.1.17] - 2026-12-10

### Fixed
- Added a clearly visible “Import spreadsheet” action to the My Collection page, linking to the one-time ODS migration workflow.


## [0.1.16] - 2026-12-10

### Fixed
- Register the static spreadsheet migration route before the dynamic collection-item detail route so the migration page opens correctly.

## [0.1.15] - 2026-12-10

### Added
- Added a one-time, review-first OpenDocument spreadsheet (.ods) migration for the named `Main` sheet, with an item preview, explicit replacement confirmation, and a downloadable import report.
- The migration creates a full safety backup including artwork before replacing collection entries. The replacement is transactional: if import fails, the previous collection remains intact.
- Imported spreadsheet rows preserve item numbers wherever unique, copy personal acquisition and audit details, normalize known system-name inconsistencies, retain regional codes, map software and hardware to the existing type hierarchy, and carry over per-copy contents and PriceCharting status.
- The nine rows whose System value is `##############` are excluded. Duplicate/variant relationships and VGCollect links are deliberately left for the user to create manually.
- Added a collection filter for entries that are not linked to VGCollect, alongside the linked-only filter.

### Data and upgrade notes
- No database schema migration. The one-time import replaces collection entries only; taxonomy records may be added for systems, regions and media formats used by the spreadsheet. Existing backups, artwork and catalogue data are retained.
- Source release years outside the supported 1950–2200 range are imported as unset and listed in the migration report. The duplicate source item number is resolved using the lowest available positive number.

## [0.1.14] - 2026-12-09

### Added
- Added a review-first Link to VGCollect action for manually created collection items. The user pastes one individual item URL, reviews the fetched release details, and explicitly confirms the exact release before its source reference is attached to the existing item.
- Linking an existing item preserves its item number, internal identity, condition, purchase details, physical contents, PriceCharting status, comments, relationships and audit history. It does not create another collection entry or automatically overwrite catalogue fields.
- Once linked, the existing per-field Refresh VGCollect data workflow becomes available for that item.
- Added the Condition value to the item-view section and renamed it “Condition and physical contents”.
- Added explanatory Display order labels and help text to every Taxonomy Manager section.

### Data and upgrade notes
- No database migration or reset. VGCollect linking adds a source reference to the selected existing collection item; existing personal and collection data is preserved.


## [0.1.13] - 2026-12-08

### Added
- Replaced automatic-only item numbering with editable, collection-wide unique positive item numbers. New entries suggest the lowest available number; gaps are reused, existing numbers are never renumbered, and the database enforces uniqueness.
- Added an optional per-copy Condition dropdown: Sealed, Mint, Very good, Good, Reasonable, Poor or Terrible. Condition is independent for every physical copy and is not changed by audits.
- Added persistent local artwork caching for VGCollect covers. Images are downloaded during import confirmation, validated as public HTTPS image files, and served from the app configuration folder rather than hotlinked from VGCollect.
- Added a review-first Refresh VGCollect data action for entries with a saved VGCollect source. Each available metadata field can be selected individually; personal copy data, aliases, condition, contents, PriceCharting and audit history are excluded.
- Added an app-specific persistent configuration folder with `artwork/`, `backups/` and `exports/` directories.
- Added compressed PostgreSQL custom-format backups, timestamped `.tar.gz` archives, automatic backups, configurable interval and retention, backup history, download, archive validation and confirmed restore. Restore always creates a compressed safety backup first and reapplies forward migrations.

### Data and upgrade notes
- Added a forward-only migration to remove the identity-only restriction from `entry_number`, add optional `condition`, and add a local artwork path to asset metadata. Existing entry numbers, UUIDs, relationships, contents and audit history are preserved.
- No database reset or data import is required. Existing records retain their current item numbers and have an unset condition until edited.

## [0.1.12] - 2026-12-05

### Changed
- Replaced the large Delete entry section at the bottom of the item page with a compact trash-can icon in the bottom-right corner of the Item details panel.
- Kept the confirmation prompt and server-side relationship protection. The icon is visibly disabled, with an explanatory tooltip, while the item has linked copies or variants.
- Added a regression test for the delete icon's placement and accessible label.
- Increased the VGCollect single-page request timeout from 12 to 30 seconds (connection timeout 8 seconds) to tolerate slower responses.
- Added an animated spinner and live status message while the VGCollect preview is being fetched; the submit button is disabled to prevent duplicate submissions.

### Data and upgrade notes
- No database migration or reset. Existing collection records and relationships are unchanged.


## [0.1.11] - 2026-12-05

### Fixed
- Moved the Delete entry panel into the rendered item-detail content block. The previous placement was inside the page-title block, so the control was never displayed.
- VGCollect Item Number now populates Product code, and VGCollect Barcode populates Barcode, using the visible labelled fields ahead of generic structured metadata.
- Added regression tests for delete-panel placement and both VGCollect field mappings.

### Data and upgrade notes
- No database migration or reset. Existing collection records are unchanged; these mappings apply to new Add by link previews.


## [0.1.10] - 2026-12-05

### Added
- Added a confirmed Delete entry action to each collection item's detail page.
- Deletion removes the selected physical-copy record and its dependent per-copy contents, audit history, media associations and imported source references; it does not delete other collection entries.
- Prevented deletion of a main item while copies or variants still point to it. Those entries must first be unlinked or reassigned, preserving the relationship model.

### Data and upgrade notes
- No database migration or reset. Existing collection data is retained; deletion is an explicit user action and cannot be undone.


## [0.1.9] - 2026-12-02

### Fixed
- Improved VGCollect release-date extraction. Release year now recognizes structured JSON-LD dates, common release-date metadata and visible Release Date / Released label-value fields on the item page.
- The extracted year is prefilled in the editable Release year field during Add by link review.

### Changed
- Replaced multi-select media-format checkboxes with a single-choice dropdown on manual item creation, VGCollect import review and item editing.
- Existing records with multiple legacy media-format associations are preserved unless the user deliberately chooses a replacement format.

### Data and upgrade notes
- No database migration or destructive data change. Existing collection entries, source references, artwork and media associations remain intact.


## [0.1.8] - 2026-12-02

### Changed
- Enabled user-initiated VGCollect single-item link imports by default. The integration retrieves only the exact public item page submitted by the user; no login, account, API key, bulk crawling or background scraping is used.
- Added a forward-only Alembic migration that enables the existing VGCollect provider record on upgrade. Existing collection entries and personal copy data are untouched.
- Kept the provider configuration switch respected: if it is explicitly disabled, the import page explains this and leaves manual entry available.
- Updated the Home Assistant image smoke test to verify that the VGCollect preview action is enabled after migrations.

### Safety
- Continues to reject non-VGCollect URLs, non-HTTPS URLs, non-item paths, credentials, non-standard ports, private/reserved DNS results and redirects.
- Keeps bounded response size and request timeouts; does not attempt to evade blocks or access controls.
- Metadata remains a draft until the user reviews and confirms it.

### Data and upgrade notes
- One additive migration updates only the VGCollect provider's enabled flag. No collection records, catalogue data, or personal copy fields are modified or deleted.


## [0.1.7] - 2026-12-02

### Added
- Added a user-initiated VGCollect “Add by link” workflow for one individual item page at a time.
- Fetches only direct HTTPS VGCollect item URLs, with hostname allowlisting, public-DNS validation, redirects disabled, a 12-second timeout and a 2 MB response limit.
- Extracts available title, description, cover image URL, product code, barcode, release year and publisher metadata from Open Graph and JSON-LD.
- Shows an editable preview and requires explicit confirmation before creating a collection entry.
- Records the source URL and optional cover-art reference; personal copy data, purchase information, contents and PriceCharting status remain untouched.
- VGCollect retrieval is disabled by default until its automated-access terms are confirmed; manual entry remains available. The integration never bypasses access controls.
- When enabled, platform and region hints are inferred from structured metadata and common title suffixes (EU/PAL, JPN/NTSC-J, US/NTSC-U), but remain editable in the preview.

### Data and upgrade notes
- Additive feature only. No database schema changes or data migrations; existing collection data remains in persistent `/data`.


## [0.1.21] - 2026-12-10

### Changed
- Standardized displayed purchase, last-audited and audit-history dates to `YYYY-MM-DD`.
- Simplified the VGCollect refresh review: matching values are highlighted with a green MATCH indicator, unchanged matches no longer offer redundant updates, and fetched values are displayed without editable input boxes or separate Current/Fetched comparison lines.
- Kept the per-field update checkboxes for values that differ and retained explicit selection before applying changes.

### Data and upgrade notes
- Presentation and review-flow changes only. No database migration or collection reset; existing collection entries, source links, artwork, backups and taxonomy are preserved.

All notable user-facing changes to the SAVG Tracker Home Assistant app are recorded here, with the newest release first.

## [0.1.33] - 2026-12-12

### Fixed
- Preload the Home Assistant native barcode bridge on the collection page before the user taps Scan barcode. The Companion scanner must be invoked synchronously during the tap; the previous release checked for a bridge that had never been loaded on that page, so it always followed the scanner-page fallback.
- Retain the real scanner-page link whenever the bridge is not ready or native launch is unavailable.
- Added regression coverage for collection-page bridge preloading and direct launch.

### Data and upgrade notes
- Barcode launch fix only. No database migration or collection reset; all collection data is preserved.

## [0.1.6] - 2026-12-02

### Fixed
- Fixed the underlying Home Assistant Ingress stylesheet failure: the middleware no longer writes the external Ingress prefix into Starlette's `root_path`, which was causing mounted static-file routes to return 404.
- Store the Ingress prefix in request state and use it only for generated page URLs and redirects.
- Added an Ingress smoke test that fetches the stylesheet through the prefixed request path, not merely from the container root.

### Data and upgrade notes
- No database schema changes or data migrations. Existing collection data remains in persistent `/data`.

## [0.1.5] - 2026-12-02

### Fixed
- Fixed the empty Ingress base URL fallback: non-Ingress requests now use `/` rather than the malformed `//`.
- Made CSS and JavaScript cache-busting versions derive from the actual application build version.
- Passed the Home Assistant app version into the container and startup banner, so logs identify the running release accurately.
- Updated backend tests and image smoke checks to verify the redesigned dashboard, base URL, and served stylesheet in both ordinary and Ingress-prefixed requests.

### Data and upgrade notes
- No database schema changes or data migrations. Existing collection data remains in persistent `/data`.

## [0.1.4] - 2026-12-02

### Fixed
- Corrected Home Assistant Ingress asset URL handling by using paths relative to an explicit Ingress base URL.
- Added a versioned stylesheet URL to prevent browsers reusing a stale cached stylesheet.
- Corrected the release smoke test to match the redesigned dashboard rather than the old dashboard heading.
- Strengthened the image smoke test to verify the redesigned page shell and stylesheet link before publishing a release.

### Changed
- Re-published the interface redesign as a new version after the 0.1.3 image was not confirmed as successfully built and published.

### Data and upgrade notes
- No database schema changes or data migrations. Existing collection data remains in persistent `/data`.

## [0.1.3] - 2026-12-02

### Changed
- Replaced the basic browser-default presentation with a cohesive dark collection-manager interface.
- Added desktop sidebar navigation and compact mobile navigation.
- Redesigned the dashboard, catalogue checklist, recent additions and collection browser.
- Refreshed search/filter controls, tables, buttons, forms, panels and status indicators.
- Added responsive layouts while retaining FastAPI/Jinja/HTMX and the existing PostgreSQL database.

### Release note
- The 0.1.3 image was not confirmed as successfully built and published; the corrected release is 0.1.4.

### Data and upgrade notes
- Presentation-only changes; no database schema changes or data migrations.

## [0.1.2] - 2026-12-02

### Fixed
- Fixed stylesheet and JavaScript asset URL generation to use the Home Assistant Ingress root path explicitly.
- Added a release smoke-test check that confirms the built app serves its CSS stylesheet.

### Data and upgrade notes
- Existing collection data remains in the persistent `/data` directory. No database reset or data migration is required for this change.

## [0.1.1] - 2026-12-02

### Fixed
- Fixed Home Assistant Ingress client-IP detection. Uvicorn no longer rewrites the proxy client address before the app's Ingress access check, allowing legitimate Home Assistant Ingress requests to reach the interface.
- Kept the Ingress-only access restriction in place; this change does not expose a direct app port.

### Changed
- Bumped the Home Assistant app version so Supervisor can detect and offer the update.

### Data and upgrade notes
- Existing collection data is retained in the persistent `/data` directory. This release does not intentionally reset or replace the database.
- The app continues to use the bundled PostgreSQL database and automatic Alembic migrations at startup.

## [0.1.0] - 2026-12-02

### Added
- Initial AMD64 Home Assistant app packaging with Home Assistant Ingress.
- Bundled PostgreSQL 18 database, persisted under `/data`.
- Automatic database schema migration at startup.
- Europe/Lisbon default timezone, configurable through app options.
- Collection dashboard and server-rendered collection interface.
- Create, browse, view and edit individual physical collection entries.
- Per-copy contents checklist with Yes / No / N/A states, including Box, Manual, Manual PT, OBI, Media, Sleeve, Registration Card and Flyer/Catalog.
- Description fields for Registration Card and Flyer/Catalog when present.
- Per-copy PriceCharting tracking status and URL field; no valuation or pricing features.
- Optional user-managed duplicate and variant relationships between separate physical copies.
- Audit history and filters for items by audit recency.
- Taxonomy management for regions, systems, media formats and item types.
- Dashboard metrics separating physical-copy completeness, catalogue checklist coverage and PriceCharting tracking coverage.

### Notes
- Catalogue provider imports and configurable backup/restore workflows are still in development.
- The app is focused on physical collection management, not playthrough tracking, playtime or market valuation.
