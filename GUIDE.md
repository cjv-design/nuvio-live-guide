# Live Favourites and Weekly Picks

The [live add-on](https://raw.githubusercontent.com/cjv-design/nuvio-live-guide/main/manifest.json) and the [weekly add-on](https://raw.githubusercontent.com/cjv-design/nuvio-live-guide/main/weekly/manifest.json) supply catalogues only. Each card opens through the providers already installed in Nuvio. No playback credentials or stream addresses are required here.

## Home

Install a manifest once. For a new profile, import [Live Favourites](Live_Favourites.json) and [Weekly Picks](weekly/Collections.json) from downloaded copies using the **Merge** option in Collections. The add-ons keep their individual catalogues off Home so the folders can organise them. A weekly refresh keeps the same folder IDs.

**Pick Something For Me** contains Friday Night In, Childhood Rewind, Mind Blown, Backstage Pass, Guilty Pleasures, Down the Rabbit Hole, Hidden Gems and Late Night TV.

**Saturday Morning TV** includes two era collections, Classic Simpsons & Adult Animation, Old School MTV and Aussie Childhood Classics. Some categories contain mature programmes.

## Now & Next

Download [Now_Next.html](Now_Next.html) and open the file in a browser. Internet access is needed for the schedule. It reads the public [Hobart XMLTV listings](https://github.com/matthuisman/i.mjh.nz/tree/master/au/Hobart) from Matt Huisman, XMLTV.net and NZXMLTV.com. The seven supported stations use their exact regional identifiers. The guide follows Hobart time, supports a 24-hour look-ahead and leaves schedule gaps unfilled. Only programme data and its retrieval time are cached locally. To tune in, open the channel in Live Favourites.

## Maintenance

[Catalogue care](https://github.com/cjv-design/nuvio-live-guide/actions/workflows/catalogue.yml) runs after changes to main, on demand and daily at 20:43 UTC. This falls on the following morning in Tasmania. GitHub can delay scheduled jobs.

* **Audit** checks each live ID against `live-index.json`, verifies the folder and catalogue mapping and tests the image links. The guide sample in the run summary is timestamped. Coverage depends on the regional schedule.
* **Refresh** builds selections on Friday, or the next successful run if interrupted. It chooses from the public editorial pools in `picks.json`. Films are checked against Cinemeta, series against TVmaze by title and first year. It avoids repeating last week's titles when possible and keeps The Simpsons as the anchor of its collection. The selection uses no account history.
* Each Thursday, a rehearsal tests the following week's selection. A manual run also rehearses when the current edition is already published. This preview writes no catalogue files.
* A new edition must pass all size, artwork and identity checks before a single commit updates `weekly/`. A failed build leaves the previous edition in place. Playback and provider availability must be checked separately on the TV.

## Recovery

Open a failed run, check the affected names and retry temporary network failures. For an intentional channel change, update its catalogue and the corresponding entry in `live-index.json` together. For an editorial change, update the public title pool. Only put public catalogue information in this repository.

The [live backup](https://github.com/cjv-design/nuvio-live-guide/tree/backup/live-favourites-v1) preserves the original seven categories and artwork. [Weekly history](https://github.com/cjv-design/nuvio-live-guide/commits/main/weekly/) keeps past editions. Restore only the affected files from a known working commit and run Catalogue care. Private Nuvio profile exports should stay outside this repository.
