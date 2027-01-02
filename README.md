# CS2 Guide

Where professional Counter-Strike 2 players stand and which grenades they throw, worked out from over 3,000 recorded games and shown on 3D models of the game's maps.

**[cs2.chrisj.uk](https://cs2.chrisj.uk)**: free, no account, works on a phone.

[![A smoke grenade on the map Mirage: its flight path from the attackers' spawn drawn over a 3D model of the map, beside pictures from the game of where to stand, where to aim and where it lands](docs/images/lineup.webp)](https://cs2.chrisj.uk/#mirage/t/lineups/all/mirage-t-s198)

I play Counter-Strike 2, and I wanted to know two things for every map and both sides: where to be, and what to throw from there. A smoke grenade thrown from exactly the right spot at exactly the right angle blocks a doorway on the far side of the map. Players call that throw a lineup. Guides tend to show what one person likes. I wanted the answer to come from what the best players do again and again in real matches, shown clearly enough to copy in the middle of a game.

## What it does

- **Over 2,400 lineups, each repeated by at least three professionals.** The one in the picture was thrown 280 times by 89 players, from the same spot with the same aim. A few smokes belong to the exact spot the game starts you on: hold one key, run straight and throw.
- **All but one have been thrown again in the real game.** A script stands in CS2 where the professional stood, throws, reads from the game's log where the grenade went, and corrects itself until it lands where theirs did. The pictures and clips come from those takes.
- **About 290 positions, found by what players could see.** A spot counts because that is where players meet the first enemy of the round, or hold and wait, and not because many of them ran through it. Each shows how often it is used and how often those rounds are won.
- **Throws that look pointless, explained.** Some fire grenades land on a roof where nobody ever stands. They are there to set off the other team's smoke in mid-air, and the site says so and films it happening. One thrown into the yard on Nuke cut a smoke short in 34 of the 37 rounds where one came past.
- **Maps lit like the real ones.** The roofs are cut off so you can see in, but they still cast their shade, and daylight still comes through the doors and windows. The defenders' side is lit as a cool sunrise and the attackers' as a warm sunset, so you can tell which one you are looking at.
- **Works with no signal.** Any map can be saved to the device with all its pictures and clips, about 1 GB for all ten. There is an Android app that goes on saving while it is closed.

[![The defenders' positions on Mirage: numbered spots on the 3D map, coloured by which of the five players covers them, with lines joining spots that are usually one or the other](docs/images/positions.webp)](https://cs2.chrisj.uk/#mirage/ct)

Positions on the defending side. Each colour is one of the five players, and a line joins two spots when a team usually fills one or the other.

## How it works

```mermaid
flowchart TD
    R[Match recordings] --> S[Who could see whom,<br>8 times a second]
    R --> T[Every grenade: stance,<br>aim, strength, flight]
    S --> P[Positions]
    T --> L[Lineups]
    P --> F[Filmed in CS2<br>by a script]
    L --> F
    G[Map files from the game] --> S
    G --> M[3D models with<br>the light worked out]
    F --> W[The site]
    M --> W
```

**Positions.** The first version showed where players stood 20 seconds into the round. It had people staring at walls, and nobody in the window on Mirage, one of the best-known spots in the game. What you need to know is where you will be, and where you will be looking, when you see the first enemy. So now, for every player in every round, [`contact.mjs`](pipeline/contact.mjs) looks for the first moment an enemy is in view. It casts rays from the player's eyes through the map's own collision mesh, sees through glass and fences, and stops at walls and at any smoke that is up. Those moments are grouped by where the player stood and which way they looked. A group becomes a numbered position when it turns up in at least 7% of the rounds where both teams are fully armed, and [`wide.py`](pipeline/wide.py) adds the places that are held rather than fought from.

**Lineups.** [`library.py`](pipeline/library.py) groups throws by position, aim, strength, stance and movement together, then checks that they land in the same place. Two throws from different corners stay separate even if they land together, because to a player they are different things to learn.

**Filming.** Copying a professional's position and view into the game is not enough. They are often running, in mid-jump or still turning as the grenade leaves. [`exact.py`](pipeline/exact.py) takes their movement at 64 samples a second and works out how to make the same throw with the crosshair held still, which a person can copy. Then it practises: throw, read the log, correct the aim, the run and the timing, and throw again. A smoke has to land within 60 game units of theirs, about a metre and a half. To cut hours of video into clips, [`sync.py`](pipeline/sync.py) slides the log along the recording until the teleports in one match the hard cuts in the other.

**The 3D maps.** [`maquette/`](pipeline/maquette) turns the game's map files into models small enough for a web page. The light that bounces into rooms is traced in advance through the whole map, roofs included. A computer works out the sun's shadows live, which takes about sixty texture reads for every pixel of every frame. My tablet, a Galaxy Tab S6 Lite, can't do that. But the light doesn't depend on where you look from, so on touch screens the page works it out once, stores it as a picture and reads it back. If a graphics card refuses both, the guide falls back to a flat map.

**Proving whose they are.** Filming all this took far longer than copying it would. So [`fingerprint.py`](pipeline/fingerprint.py) hides two marks in every picture and clip: one says whose it is, and the other is different in each file, so a screenshot or a crop found elsewhere can be traced to the original. The marks go into an uncompressed copy that is then compressed once, so nothing is compressed twice. In a test on 109 files they added 0.2% to the size of the pictures and 0.3% to the clips.

**The site** is plain JavaScript with Three.js for the maps, with no framework and no server of its own. The page is on Vercel, and the pictures and clips are on Cloudflare R2. Each release lists every file by its digest, so a saved copy downloads only what changed.

The full account of the data, step by step, is in [`pipeline/README.md`](pipeline/README.md). The [3D engine](pipeline/scene/README.md), the [map models](pipeline/maquette/README.md), the [Android app](android/README.md) and the [tests](tests/README.md) each have their own.

## Running it

Clone it and open `index.html`. There is nothing to build, and the pictures and clips come from the live site.

On Windows with CS2 installed, `Start CS2 Guide.cmd` opens a local copy with an extra button on each lineup, which puts you in the game at the right spot with the right aim. That copy of the game is for local play only, so restart it before you queue online.

The pipeline is here to be read. Running it takes about 130 GB of recordings, a copy of CS2 and some editing of paths.

## How far to trust it

- Most differences in win rate between spots are smaller than their margin of error, which the site shows. How often a spot is used is the more reliable number.
- Overpass, Train and Vertigo use older matches, so those maps may have changed since.
- The names of places and the aiming tips were written by AI from the pictures and coordinates.

## Credits

Match data: [weyoung-open-lab/cs2-s-tier-demos](https://github.com/weyoung-open-lab/cs2-s-tier-demos), and from Hugging Face [blanchon/opencs2_dataset_demo](https://huggingface.co/datasets/blanchon/opencs2_dataset_demo), [Malekbennabi3/CS2_MAJOR](https://huggingface.co/datasets/Malekbennabi3/CS2_MAJOR) and [skkwowee/chimera-cs2](https://huggingface.co/datasets/skkwowee/chimera-cs2). Nearly all of it is the first, whose recordings come from HLTV.org and whose terms allow non-commercial research and teaching only.

The maps, icons and pictures of the game belong to Valve. This is a non-commercial fan project, not affiliated with Valve or any team.
