-- How a photo is shown: 'fit' = whole photo, letterboxed (default); 'fill' = fill the screen, edges cropped.
ALTER TABLE photos ADD COLUMN fit TEXT NOT NULL DEFAULT 'fit';
