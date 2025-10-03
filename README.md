# PyClue – Cluedo Classic (Pygame)

A lightweight, Pygame-powered take on **Clue/Cluedo** that runs on Windows 11 (Python 3.10+).  
UI text is **English**; source comments are in English.

---

## Highlights

- **Classic Cluedo mechanics**: secret envelope (Suspect + Weapon + Room), dealt hands, roll & move each turn, and you can **suggest only in the room you’re currently in**.
- **Rolling & moving for everyone**: both the **Human** player and **all AI players** roll and move across the board.
- **Room-seeking AIs**: AIs head for doors/rooms to keep suggesting.
- **Smarter AI information handling**: AIs learn from passes and shown cards; they bias toward early disproof and unseen information; they become more decisive about accusing as uncertainty shrinks.
- **Disprove flow**: players after the suggester (clockwise) try to **show** a matching card; if no one can, that’s strong evidence for the envelope.
- **Victory**: correct **accusation** wins. **House rule**: if **only one active player remains** (others eliminated), the game immediately goes to the **Winner** screen.
- **Optional music**: a subtle, looping C64‑style OGG during the board scene.

---

## Installation

### 1) Python & virtual environment (Windows 11)
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> `requirements.txt` includes **pygame** and **Pillow**.

### 2) Run
```bash
python main.py
```

---

## Project layout

```
project/
├─ assets/
│  ├─ images/          # board, buttons, backgrounds
│  ├─ fonts/           # optional custom fonts
│  └─ music/           # OGG loops, e.g., c64_mystery.ogg
├─ py_components/
│  ├─ models/
│  │  ├─ cards.py      # card enums (Suspect, Weapon, Room)
│  │  └─ game_state.py # rules, turn flow, AI knowledge
│  ├─ scenes/
│  │  ├─ main_menu.py
│  │  ├─ player_setup.py
│  │  └─ board/
│  │     ├─ scene.py   # main gameplay scene (board, HUD, modals)
│  │     └─ modals.py  # Suggest/Accuse/Show Card dialogs
│  ├─ utils.py         # shared helpers (e.g., render_text)
│  └─ engine.py        # app/scene loop and switching
├─ config.py           # asset paths & knobs (images, fonts, music)
├─ main.py             # entry point
└─ requirements.txt
```

---

## Configuration (images, music, fonts)

Edit **`config.py`** to point to your assets:

- **Images**  
  - `IMAGES_DIR`, e.g., `assets/images`  
  - `START_IMAGE = f"{IMAGES_DIR}/start.jpg"` – main menu artwork  
  - `IMG_BUTTON  = f"{IMAGES_DIR}/button.png"` – button sprite

- **Music**  
  - `MUSIC_OGG = f"{ASSETS_DIR}/music/c64_mystery.ogg"` (recommended OGG)  
  - The board scene loops it quietly.

If an asset is missing, the game uses fallbacks or continues silently.

---

## Controls

**Keyboard** (movement):
- **Arrow keys** – Move your pawn the number of steps you rolled. Step onto a **door tile** to **enter a room**.

**Mouse** (UI & dialogs):
- **Roll** – Click the **Roll** button in the HUD to roll the dice.
- **Suggest** – When inside a room, click **Suggest**, pick a **Suspect** and **Weapon** (the **Room** is where you stand).
- **Accuse** – Use the **Accuse** button when you want to make a final accusation. **Wrong accusation** eliminates you.
- **Show Card** – When asked to disprove a suggestion, click one matching card in the dialog.

**Other**:
- **F11** – Toggle fullscreen.

> The game is primarily mouse‑driven for UI, and arrow keys for movement. There’s no separate key to “enter a room”: just move onto a door tile.

---

## Rules (summary)

### Objective
Identify the **Suspect**, **Weapon**, and **Room** hidden in the envelope.

### Setup
At start:
- One **Suspect**, one **Weapon**, and one **Room** card go into the **Case File** (the envelope).
- The remaining cards are dealt evenly among all players (Human + AIs). Your hand is secret.

### Turn structure
1. **Roll** the dice.  
2. **Move** using the **Arrow keys** (up to the dice total). You can step through doors into rooms.  
3. **Suggest** *(only if you are in a room)*: choose a **Suspect** and a **Weapon**; the **Room** is your current room.  
4. **Disprove**: starting with the next player clockwise, each tries to **show** one matching card. The first who can show, does; if no one can, the suggestion stands undisproved.  
5. **Accuse** *(optional at end of your turn)*: name a **Suspect, Weapon, Room** triple.
   - **Correct** → you **win** immediately.
   - **Wrong** → you are **eliminated** (you no longer take turns).

### End of game
- A player makes a **correct accusation**, **or**
- (**House rule**) if **only one active player** remains (all others eliminated), the game immediately shows the **Winner** screen.

---

## AI behavior (short)

- AIs **roll and move** like the Human player, deliberately aiming for doors/rooms to make suggestions.
- They **learn** from **passes** (cannot disprove) and **shown cards**; they prefer suggestions likely to be disproved early and that involve **unseen** cards.
- When their candidate sets shrink enough, they become **more aggressive** about accusing.

---

## Troubleshooting

- **No music**: ensure `config.MUSIC_OGG` points to an existing `.ogg`. Restarting the game or checking the default audio device can help with Pygame mixer issues.
- **Fullscreen** not toggling: make sure the window has focus when pressing **F11**.
- **Missing images**: verify `START_IMAGE` / `IMG_BUTTON` paths in `config.py` and that the files exist under `assets/images`.

---

## License

Created by Tamas Rózsahegyi.  
Code: Apache 2.0 • Assets: CC BY-NC 4.0

---

## Credits

Thanks to the Pygame community and the classic Clue/Cluedo for the inspiration.
