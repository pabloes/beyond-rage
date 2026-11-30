# Efectos de sonido generados con IA (AR-151)

Modelo `stable-audio-3-sfx` (ai-studio, `generate_audio` con `kind="sfx"`, `prompt`, `duration`, `seed`). Salida: mp3 estéreo 44,1 kHz.

`bat_dive`, `die_bat` y `step` no se regeneran (quitados en AR-47 y AR-59). `tools/gen_sfx.py` queda como respaldo: ejecutarlo sobrescribe estos clips.

## Reproducir

1. Generar cada fila y guardar el resultado como `<nombre>.mp3` en una carpeta vacía (p. ej. `.tmp/sfx/raw/`).
2. `python3 -I tools/ref/audio/process_sfx.py tools/ref/audio/sfx_manifest.json .tmp/sfx/raw assets/audio/fx`

`process_sfx.py` lee `sfx_manifest.json` (los mismos datos que esta tabla): recorta el silencio, corta a «corte», funde la salida, iguala al RMS con limitador suave y cierra los bucles con fundido cruzado.

| archivo | semilla | duración (s) | corte (s) | RMS (dBFS) | trabajo | fichero | prompt |
|---|---|---|---|---|---|---|---|
| `pulse.mp3` | 1101 | 1 | 0.12 | -23 | `j_vGDovO2iBaop` | `f_Q3FkonlZ9MZo` | short dry sci-fi energy blaster shot, single tight laser zap, crisp attack, very short decay, no reverb, no echo, retro arcade game sound effect |
| `cannon.mp3` | 1102 | 1 | 0.35 | -18 | `j_o5vbakQTL1r2` | `f_5hheoZuRbidE` | short dry heavy plasma cannon shot, deep punchy low thump with a brief electric crack, tight, no reverb, no echo, no tail, arcade game sound effect |
| `charge.mp3` | 1103 | 2 | 1.4 | -19 | `j_D26TeMXXok2o` | `f_bHYMyn4sIn5o` | sci-fi energy weapon charging up, rising electric whine that climbs in pitch, steady buildup, no impact at the end, game sound effect |
| `ready.mp3` | 1104 | 1 | 0.2 | -22 | `j_qF2GEtEOlE4D` | `f_aSyH7LlXmfDV` | two quick bright high electronic beeps, weapon ready notification, clean synth blip, game UI sound effect |
| `jump.mp3` | 1105 | 1 | 0.3 | -22 | `j_4ImfTINQ2x7i` | `f_Q7U5MRhsqFNN` | quick character jump, short whoosh of air with a light upward swish, arcade platformer sound effect, dry |
| `djump.mp3` | 1106 | 1 | 0.35 | -22 | `j_i5Du9pbpox_p` | `f_gFb_oJTaFSFe` | double jump in mid air, quick bright magical upward swoosh with a shimmering sparkle, arcade platformer sound effect, dry |
| `land.mp3` | 1107 | 1 | 0.25 | -22 | `j_b6VtLrob-Vsa` | `f_2A-rXku-69CA` | light character landing on stone floor, short soft dull thud, footfall impact, dry, no reverb |
| `hurt.mp3` | 1108 | 1 | 0.4 | -15 | `j_rOwUJ5cHCoXn` | `f_pPSLDAP5PSNs` | player takes damage in a sci-fi game, short harsh distorted electric glitch buzz, bitcrushed hit, dry |
| `death.mp3` | 1109 | 4 | 2.6 | -14 | `j_lQupuiGzjHnh` | `f_ygNgDzlE7oqh` | player death in a sci-fi arcade game, long descending wobbling electronic tone falling down, dark fading tail, game over |
| `hit.mp3` | 1110 | 1 | 0.18 | -18 | `j_nE4f-YT6PO3T` | `f_mVulc_dtlrtR` | short metallic impact, energy bolt hitting a robotic enemy, sharp clank with a spark, very short, dry, no reverb |
| `die_viper.mp3` | 1111 | 1 | 0.6 | -18 | `j_uSyMV4n9BHJj` | `f_sqm2Wwx6esU_` | robotic snake creature destroyed, electrical short circuit with crackling sparks and a fizzle, game enemy death sound effect |
| `die_spitter.mp3` | 1112 | 1 | 0.7 | -17 | `j_82rj0pkFO42D` | `f_C8S2282FmNmx` | carnivorous plant monster bursting, wet squelchy pop followed by bubbling goo, game enemy death sound effect |
| `viper_charge.mp3` | 1113 | 1 | 0.9 | -19 | `j__Q1nlhcC3oSA` | `f_5rAKuorOyFVj` | energy beam charging up, resonant humming electric buzz that swells in volume, warning before a laser attack, sci-fi |
| `viper_beam.mp3` | 1114 | 1 | 0.55 | -15 | `j_0SRS7LmcxE2R` | `f_Nf7yGqSf7AO8` | short green laser beam blast, choppy stuttering electric zap, sci-fi weapon, dry |
| `spit.mp3` | 1115 | 1 | 0.3 | -19 | `j_J5mrJiOg5ygY` | `f_lyw8LiOpb_8L` | monster plant spits a bomb, short wet mortar launch, hollow pop with a spitting splat, game sound effect |
| `boom.mp3` | 1116 | 2 | 1.0 | -10 | `j_Hn2-aXaMshHo` | `f_fH53MqaTfaQD` | small bomb explosion, punchy blast with a deep sub boom and short rumble tail, game sound effect |
| `door.mp3` | 1117 | 6 | 2.8 | -14 | `j_O_t5DB3ma5rz` | `f_La8GtFEAd0pl` | massive stone gate sliding open, long heavy grinding rock rumble, ending with a glowing magical synth chord, dark castle |
| `victory.mp3` | 1118 | 2 | 2.0 | -14 | `j_AMbhS6-H4c2m` | `f_KKYrlZEa9a7b` | level complete jingle, short bright synth arpeggio rising into a triumphant chord with echo, retro futuristic arcade |
| `click.mp3` | 1119 | 1 | 0.08 | -24 | `j_lslCadsKe9tt` | `f_Ula6FTkqwjCG` | tiny crisp UI click, single short electronic tick, interface button press, dry |
| `alert.mp3` | 1120 | 1 | 0.55 | -18 | `j_8XRFMeG4d5L5` | `f_aVDS598H4MPb` | two-tone electronic alert chime, entering a new zone, short synth warning beep beep, game UI |
| `boss_roar.mp3` | 1121 | 6 | 2.8 | -14 | `j_hopz_0YALShp` | `f_iwUjvnEq9Ya9` | huge monstrous wolf beast roar, deep guttural growl with a distorted demonic edge, boss introduction, powerful, one long sustained roar |
| `boss_rage.mp3` | 1122 | 5 | 2.2 | -13 | `j_jG9HtadX8laP` | `f_dZiwD8O00a_K` | enraged monster beast scream, higher pitched furious roar, heavily distorted and saturated, boss second phase, one long sustained scream |
| `boss_grunt.mp3` | 1123 | 1 | 0.5 | -17 | `j_ujHurgjIx2kV` | `f_rjDlkCU6O1em` | big beast short pained grunt, low growl when staggered, monster hurt, dry |
| `boss_swing.mp3` | 1124 | 1 | 0.35 | -18 | `j_AH63M7A70NzV` | `f_06Uf0KSISnB5` | heavy fist swinging through the air, fast deep whoosh, missed punch, dry |
| `boss_dash.mp3` | 1125 | 1 | 1.0 | -16 | `j_qeMA5pgZ0u4V` | `f_WXw664YwV4YD` | giant beast charging forward, rumbling rush building up, heavy stampede whoosh across a stone hall |
| `boss_step.mp3` | 1126 | 1 | 0.25 | -19 | `j_rEHzg0bc2SZA` | `f_PS_Xd6KTjGYQ` | single heavy footstep of a huge 300 kg monster on stone floor, deep thud, dry |
| `boss_wall.mp3` | 1127 | 2 | 1.15 | -12 | `j_KUFtY56Ab-gg` | `f_OjA3JzcIQkzE` | huge beast crashing into a stone wall, massive impact with crumbling rocks and a dazed ringing, game sound effect |
| `boss_leap.mp3` | 1128 | 1 | 0.5 | -19 | `j_OqsBUNFNooEn` | `f_Hs4Q5ABMuwv3` | heavy monster leaps into the air, powerful push off and a rising whoosh of air, dry |
| `boss_slam.mp3` | 1129 | 2 | 1.4 | -11 | `j_8J51rho7gBRy` | `f_e3iT7o9J_rx4` | giant monster ground slam, earth shaking heavy impact followed by shockwaves rolling across the floor, deep boom |
| `boss_beam_wind.mp3` | 1130 | 1 | 1.0 | -17 | `j_h0UYdJfHnDZj` | `f_-geNM2xwoM9I` | dark red energy charging inside a monster mouth, rising ominous electric buildup, sci-fi beam windup |
| `boss_beam.mp3` | 1131 | 1 | 0.9 | -11 | `j_Q_zGhwtw59SA` | `f_4_5YTW4fZEUZ` | heavy red laser beam firing, thick sustained deep humming buzz, powerful sci-fi energy beam |
| `boss_hit.mp3` | 1132 | 1 | 0.3 | -17 | `j_9TPZJXfasv6M` | `f_Xu9HiAOHm2Us` | energy shot hitting an armored beast, short dull fleshy impact with a metallic plate knock, dry |
| `boss_crit.mp3` | 1133 | 1 | 0.4 | -13.5 | `j_HqE-INIAXryw` | `f_YdJM-CvLIQUk` | critical hit on a stunned monster, strong punchy impact with a bright crunchy crack, satisfying, dry |
| `boss_defeat.mp3` | 1134 | 6 | 3.8 | -15 | `j_ysq7VcR5Bm6t` | `f_nsbtoQ2Qrfgz` | monster boss defeated, long roar slowly deflating into a dying groan, then a heavy body falling on the stone floor |
| `rift.mp3` | 1135 | 5 | 2.4 | -13 | `j_Zhqi6HB34HlG` | `f_E286uY_EzNlB` | dimensional rift tearing open, otherworldly portal opening with crackling red energy and a long deep warping whoosh |
| `amb_corridor.ogg` | 1136 | 14 | 12.0 | -28 | `j_8c9mVj87o9fm` | `f_KurNQeo5qFlf` | dark castle corridor ambience, cold wind through stone, low droning hum, distant crackling torch embers, seamless loop, no music |
| `amb_throne.ogg` | 1137 | 30 | 11.73 | -26 | `j_QTd2Z2dQ0CqP` | `f_bxb3QT4lvZ7r` | ominous throne room ambience, deep low drone, slow distant heartbeat pulse, dark sci-fi castle, no wind, no music, continuous and steady |
