# Beyond Rage — Final Stage

**A side-scrolling beat 'em up final boss fight, built in Decentraland SDK7 for the
[GAME OVER 2026](https://itch.io/jam/game-over-2026) Game Jam.**

Cross a ruined castle with your galactic gauntlets and chase Wolx into a neon
dimension. Leap between the branches to survive its attacks and punch your way to
the creature's heart. What you find in there changes what the fight was about.

▶ **Play in Decentraland:** https://decentraland.org/jump?realm=zeroxwork.dcl.eth
(desktop client · single player · full run in about five minutes)

## Controls

| Input | Action |
|---|---|
| `A` / `D` | Move |
| `W` / `Space` | Jump — press again in mid-air to double jump |
| `S` | Crouch |
| `Shift` | Walk |
| Click / `E` | Gauntlet pulse |
| Hold and release click / `E` | Charged cannon shot |
| Click / `Space` | Skip the opening cutscene |

On the start screen you choose the language of the closing cinematic: Spanish,
English, Polish or Portuguese.

## How it plays

A single run goes: opening campaign map → castle corridor with three enemy waves →
the throne room and the first duel against Wolx → the Otherside → the inside of
Wolx → ending. Death restarts you at the last checkpoint, with no grinding or
progression to farm.

## Running it locally

With the [Creator Hub](https://decentraland.org/download/creator-hub) (recommended):
download this repository and import the scene's root folder in the **Scenes** tab,
then press **Preview**.

From the command line:

```bash
npm install
npm run start
```

`npm run build` type-checks and bundles; `npm run deploy` publishes to the World in
`scene.json`.

## Layout

| Path | What |
|---|---|
| `src/` | Scene code. Entry point: `src/index.ts` |
| `scene.json` | Parcels, spawn point, World name, permissions |
| `assets/` | Models, textures, audio and video shipped with the scene |
| `assets/scene/main.composite` | Static scene content (generated, do not hand-edit) |
| `tools/` | Asset pipeline: Blender builders, texture and SFX generators, video renderers |
| `JAM.md` | Spanish version of this page, with the jam credits |

## License and credits

Source code is released under the [MIT License](LICENSE); [NOTICE](NOTICE) states what it covers. Art, audio, video, font
and 3D assets are **not** covered by it and keep their own terms — authorship,
licensing and the AI disclosure are listed in [CREDITS.md](CREDITS.md).

- Project, design and code · Pablo Estornut
- Galactic gauntlets, campaign map, Wolx design and the ending vocals in four
  languages · Beyond Rage
- Platform, SDK7 and the base avatar animations · Decentraland
