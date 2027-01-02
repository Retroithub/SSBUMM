"""SSBUMM - Super Smash Bros Ultimate Mod Maker.

Setup: pip install PySide6
For PNG textures, also get ultimate_tex_cli:
https://github.com/ScanMountGoat/ultimate_tex/releases
"""
import json
import os
import shutil
import string
import subprocess
import sys
import tempfile
import time
import wave
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from pathlib import Path

from PySide6.QtCore import QStandardPaths, QUrl, QByteArray, QPointF, QRectF, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QDesktopServices, QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
    QButtonGroup, QMenu, QColorDialog, QFrame, QInputDialog,
)

# "Display name:folder name" as the game uses it
FIGHTERS = dict(x.split(":") for x in (
    "Mario:mario,Donkey Kong:donkey,Link:link,Samus:samus,Dark Samus:samusd,"
    "Yoshi:yoshi,Kirby:kirby,Fox:fox,Pikachu:pikachu,Luigi:luigi,Ness:ness,"
    "Captain Falcon:captain,Jigglypuff:purin,Peach:peach,Daisy:daisy,"
    "Bowser:koopa,Popo:popo,Nana:nana,Sheik:sheik,Zelda:zelda,"
    "Dr. Mario:mariod,Pichu:pichu,Falco:falco,Marth:marth,Lucina:lucina,"
    "Young Link:younglink,Ganondorf:ganon,Mewtwo:mewtwo,Roy:roy,Chrom:chrom,"
    "Mr. Game & Watch:gamewatch,Meta Knight:metaknight,Pit:pit,"
    "Dark Pit:pitb,Zero Suit Samus:szerosuit,Wario:wario,Snake:snake,Ike:ike,"
    "Squirtle:pzenigame,Ivysaur:pfushigisou,Charizard:plizardon,"
    "Diddy Kong:diddy,Lucas:lucas,Sonic:sonic,King Dedede:dedede,"
    "Olimar:pikmin,Lucario:lucario,R.O.B.:robot,Toon Link:toonlink,Wolf:wolf,"
    "Villager:murabito,Mega Man:rockman,Wii Fit Trainer:wiifit,"
    "Rosalina:rosetta,Little Mac:littlemac,Greninja:gekkouga,"
    "Mii Brawler:miifighter,Mii Swordfighter:miiswordsman,"
    "Mii Gunner:miigunner,Palutena:palutena,Pac-Man:pacman,Robin:reflet,"
    "Shulk:shulk,Bowser Jr.:koopajr,Duck Hunt:duckhunt,Ryu:ryu,Ken:ken,"
    "Cloud:cloud,Corrin:kamui,Bayonetta:bayonetta,Inkling:inkling,"
    "Ridley:ridley,Simon:simon,Richter:richter,King K. Rool:krool,"
    "Isabelle:shizue,Incineroar:gaogaen,Piranha Plant:packun,Joker:jack,"
    "Hero:brave,Banjo & Kazooie:buddy,Terry:dolly,Byleth:master,"
    "Min Min:tantan,Steve:pickel,Sephiroth:edge,Pyra:eflame,Mythra:elight,"
    "Kazuya:demon,Sora:trail"
).split(","))

MODEL_TYPES = {".numdlb", ".numshb", ".numshexb", ".nusktb", ".numatb",
               ".nutexb", ".nuhlpb", ".xmb"}
ALLOWED = MODEL_TYPES | {".nuanmb", ".png"}


# What the files are for: None is the in-match skin, a number is a portrait
TARGETS = {"In-match skin": None, "Portrait: character select": 1,
           "Portrait: VS and results": 3, "Portrait: in battle": 4,
           "Portrait: Final Smash": 6,
           "Portrait: several (one crop)": "all"}
DLC = set("packun jack brave buddy dolly master tantan pickel edge "
          "eflame elight demon trail".split())


# Position of each fighter in ui_chara_db (0 is Random)
DB_ORDER = (
    "mario donkey link samus samusd yoshi kirby fox pikachu luigi ness "
    "captain purin peach daisy koopa ice_climber sheik zelda mariod pichu "
    "falco marth lucina younglink ganon mewtwo chrom roy gamewatch "
    "metaknight pit pitb szerosuit wario snake ike ptrainer pzenigame "
    "pfushigisou plizardon diddy lucas sonic dedede pikmin lucario robot "
    "toonlink wolf murabito rockman wiifit rosetta littlemac gekkouga "
    "palutena pacman reflet shulk koopajr duckhunt ryu ken cloud kamui "
    "bayonetta richter inkling ridley krool simon shizue gaogaen").split()
DB_INDEX = {code: i for i, code in enumerate(DB_ORDER, 1)}
DB_INDEX.update(miifighter=76, miiswordsman=77, miigunner=78, packun=105,
                jack=106, brave=107, buddy=108, dolly=109, master=110,
                tantan=111, pickel=112, edge=113, eflame=115, elight=116,
                demon=119, trail=120)


def write_names(root, names):
    """names maps "Fighter|c03" (or "Fighter|all") to the new name."""
    entries, slots = [], {}
    for key, new in names.items():
        who, slot = key.split("|")
        code = FIGHTERS[who]
        number = 0  # the name every costume uses by default
        if slot != "all":
            # 08 to 15 are spare, so no other costume is renamed
            number = 8 + int(slot[1:])
            slots.setdefault(DB_INDEX[code], {})[int(slot[1:])] = number
        for i, text in enumerate((new, new, new.upper(), new.upper())):
            entries.append(
                f'  <entry label="nam_chr{i}_{number:02}_{code}">'
                f"<text>{escape(text)}</text></entry>\n")
    if slots:
        rows = []
        for index in range(121):
            if index not in slots:
                rows.append(f'    <hash40 index="{index}">dummy</hash40>\n')
                continue
            values = "".join(
                f'<byte hash="n{slot:02}_index">{number}</byte>'
                for slot, number in sorted(slots[index].items()))
            rows.append(f'    <struct index="{index}">{values}</struct>\n')
        db = root / "ui" / "param" / "database" / "ui_chara_db.prcxml"
        db.parent.mkdir(parents=True, exist_ok=True)
        db.write_text(
            '<?xml version="1.0" encoding="utf-8"?>\n<struct>\n'
            '  <list hash="db_root">\n' + "".join(rows)
            + "  </list>\n</struct>\n", encoding="utf-8")
    out = root / "ui" / "message" / "msg_name.xmsbt"
    out.parent.mkdir(parents=True, exist_ok=True)
    xml = ('<?xml version="1.0" encoding="utf-16"?>\n<xmsbt>\n'
           + "".join(entries) + "</xmsbt>\n")
    out.write_bytes(("\ufeff" + xml).encode("utf-16-be"))


def changes(mod):
    """What a mod changes: files, costume folders and name labels."""
    found = set()
    for path in mod.rglob("*"):
        rel = path.relative_to(mod)
        if not path.is_file() or len(rel.parts) == 1:
            continue  # skip info.toml and the preview
        if path.name == "ui_chara_db.prcxml":
            continue
        if path.name == "msg_name.xmsbt":
            try:
                for entry in ET.parse(path).getroot():
                    found.add("name " + entry.get("label", ""))
            except (ET.ParseError, OSError, ValueError):
                pass  # unreadable name file in another mod
        elif rel.parts[0] == "fighter":
            found.add(rel.parent.as_posix())
        else:
            found.add(rel.as_posix())
    return found


def conflicts(root, dest):
    mine, result = changes(root), []
    for other in dest.parent.iterdir():
        if (other == dest or other.name.startswith(".")
                or not (other / "info.toml").is_file()):
            continue
        same = sorted(mine & changes(other))
        if same:
            result.append(f"{other.name}: {same[0]} ({len(same)} in total)")
    return result


def convert_song(source, out, loop_start):
    """Turn a song into the nus3audio file the game plays."""
    if source.suffix.lower() == ".nus3audio":
        shutil.copy2(source, out)
        return
    vgaudio = config().value("vgaudio", "")
    nus3audio = config().value("nus3audio", "")
    if not (Path(vgaudio).is_file() and Path(nus3audio).is_file()):
        raise ValueError("Set VGAudioCli and nus3audio in Settings first.")
    try:
        with wave.open(str(source)) as song:
            rate, length = song.getframerate(), song.getnframes()
    except (wave.Error, EOFError):
        raise ValueError(f"Save {source.name} as a 16-bit PCM WAV.")
    if rate != 48000:
        raise ValueError(f"{source.name} must be 48000 Hz, not {rate}.")
    start = int(loop_start * rate)
    if not 0 <= start < length:
        raise ValueError("The loop start is past the end of the song.")
    with tempfile.TemporaryDirectory() as tmp:
        lopus = Path(tmp) / "song.lopus"
        subprocess.run(
            [vgaudio, "-i", str(source), "-o", str(lopus),
             "-l", f"{start}-{length}", "--bitrate", "64000", "--CBR",
             "--opusheader", "namco"], check=True, capture_output=True)
        subprocess.run(
            [nus3audio, "-n", "-A", out.stem, str(lopus), "-w", str(out)],
            check=True, capture_output=True)


def build_mod(dest, files, info, tex_tool, preview="", names=None, allow=None):
    """Build into a temporary folder, so a failed export leaves nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "mod"
        used = set()
        for path, chara, who, slot in files:
            if chara == "bgm":  # who is the song id, slot the loop start
                out = root / "stream;" / "sound" / "bgm" / f"{who}.nus3audio"
                if out in used:
                    raise ValueError(f"Two songs both replace {who}.")
                used.add(out)
                out.parent.mkdir(parents=True, exist_ok=True)
                convert_song(Path(path), out, float(slot))
                continue
            fighter = FIGHTERS[who]
            base = root / "fighter" / fighter
            src = Path(path)
            kind = src.suffix.lower()
            if chara is not None:
                if kind != ".png":
                    raise ValueError(f"A portrait must be a PNG: {src.name}")
                ui = "replace_patch" if fighter in DLC else "replace"
                out = (root / "ui" / ui / "chara" / f"chara_{chara}" /
                       f"chara_{chara}_{fighter}_{int(slot[1:]):02}.bntx")
                if out in used:
                    raise ValueError("Only one PNG per portrait type.")
                used.add(out)
                out.parent.mkdir(parents=True, exist_ok=True)
                # Older projects hold crops in other sizes, so fix them here
                picture = QImage(path)
                if picture.isNull():
                    raise ValueError(f"Cannot open portrait: {path}")
                if (picture.width(), picture.height()) != (162, 302):
                    path = save_portrait(picture, chara, fighter)
                subprocess.run([tex_tool, path, str(out), "--format",
                                "BC7RgbaUnorm", "--no-mipmaps"],
                               check=True, capture_output=True)
                continue
            part = "motion" if kind == ".nuanmb" else "model"
            name = src.stem + ".nutexb" if kind == ".png" else src.name
            out = base / part / "body" / slot / name
            if out in used:
                raise ValueError(f"Two files would both become {name}.")
            used.add(out)
            out.parent.mkdir(parents=True, exist_ok=True)
            if kind == ".png":
                # Color maps (_col) are sRGB; other maps are not
                fmt = "BC7RgbaUnorm"
                if src.stem.lower().endswith("_col"):
                    fmt += "Srgb"
                subprocess.run([tex_tool, str(src), str(out), "--format", fmt],
                               check=True, capture_output=True)
            else:
                shutil.copy2(src, out)
        # JSON string escaping is also valid for these TOML strings
        (root / "info.toml").write_text(
            "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n"
                    for k, v in info.items()), encoding="utf-8")
        if preview:
            picture = QImage(preview)
            if picture.isNull():
                raise ValueError(f"Cannot open preview picture: {preview}")
            if picture.width() > 1280 or picture.height() > 720:
                picture = picture.scaled(1280, 720, Qt.KeepAspectRatio,
                                         Qt.SmoothTransformation)
            if not picture.save(str(root / "preview.webp")):
                raise ValueError("Could not save preview.webp.")
        if names:
            write_names(root, names)
        found = conflicts(root, dest)
        if found and allow and not allow(found):
            return False
        if not dest.exists():
            shutil.copytree(root, dest)
            return True
        backup = Path(tempfile.mkdtemp(dir=dest.parent)) / dest.name
        dest.rename(backup)
        try:
            shutil.copytree(root, dest)
        except OSError:
            shutil.rmtree(dest, ignore_errors=True)
            backup.rename(dest)
            backup.parent.rmdir()
            raise
        shutil.rmtree(backup.parent, ignore_errors=True)
        return True


def unknown_names(game, files):
    """Skin files whose names are not in the original costume folders."""
    unknown = []
    for path, chara, who, slot in files:
        fighter = FIGHTERS[who]
        if chara is not None:
            continue  # portraits are named by the app
        src = Path(path)
        kind = src.suffix.lower()
        part = "motion" if kind == ".nuanmb" else "model"
        name = src.stem + ".nutexb" if kind == ".png" else src.name
        folder = game / "fighter" / fighter / part / "body" / slot
        if not (folder / name).is_file():
            unknown.append(f"{name}  (looked in {folder})")
    return unknown


class CropView(QWidget):
    """Drag to move, scroll to zoom. The widget is the portrait frame."""

    def __init__(self, image, width, height):
        super().__init__()
        self.image = image
        self.setFixedSize(width, height)
        # Start with the whole picture visible
        self.zoom = min(width / image.width(), height / image.height())
        self.smallest = self.zoom / 4
        self.offset = QPointF((width - image.width() * self.zoom) / 2,
                              (height - image.height() * self.zoom) / 2)

    def draw(self, painter):
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(QRectF(
            self.offset.x(), self.offset.y(),
            self.image.width() * self.zoom,
            self.image.height() * self.zoom), self.image)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#666666"))
        self.draw(painter)

    def mousePressEvent(self, event):
        self.last = event.position()

    def mouseMoveEvent(self, event):
        self.offset += event.position() - self.last
        self.last = event.position()
        self.update()

    def wheelEvent(self, event):
        zoom = max(self.smallest,
                   self.zoom * 1.001 ** event.angleDelta().y())
        # Keep the point under the mouse in place
        mouse = event.position()
        self.offset = mouse - (mouse - self.offset) * (zoom / self.zoom)
        self.zoom = zoom
        self.update()

    def result(self):
        # Save at twice the frame size, drawn from the original picture
        out = QImage(self.size() * 2, QImage.Format_ARGB32)
        out.fill(Qt.transparent)
        painter = QPainter(out)
        painter.scale(2, 2)
        self.draw(painter)
        painter.end()
        return out


def crop(parent, path, chara, label):
    """Return the path of the cropped PNG, or None if cancelled."""
    image = QImage(path)
    if image.isNull():
        QMessageBox.warning(parent, "Cannot open picture", path)
        return None
    dialog = QDialog(parent)
    dialog.setWindowTitle(label)
    view = CropView(image, 512, 256 if chara == 6 else 512)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Drag to move, scroll to zoom."))
    layout.addWidget(view)
    boxes = {}
    if chara != 6:  # the wide Final Smash frame is used on its own
        for name, number in TARGETS.items():
            if isinstance(number, int):
                boxes[number] = QCheckBox(name)
                boxes[number].setChecked(chara in (number, "all"))
                layout.addWidget(boxes[number])
    layout.addWidget(buttons)
    if dialog.exec() != QDialog.Accepted:
        return None
    chosen = [n for n, box in boxes.items() if box.isChecked()]
    return view.result(), chosen if boxes else [chara]


# Fighters whose battle icon is 224x224 in the game (most are 162x162)
BIG_ICONS = set("cloud gekkouga inkling koopajr krool lucario lucas murabito "
                "palutena peach pichu pikachu pikmin pzenigame ridley rosetta "
                "shizue sonic szerosuit wiifit".split())


def save_portrait(picture, chara, fighter):
    smooth = (Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    if chara == 1:
        picture = picture.scaled(512, 512, *smooth)
    elif chara == 4:
        side = 224 if fighter in BIG_ICONS else 162
        picture = picture.scaled(side, side, *smooth)
        if fighter == "falco":  # his icon canvas is taller
            tall = QImage(162, 302, QImage.Format_ARGB32)
            tall.fill(Qt.transparent)
            painter = QPainter(tall)
            painter.drawImage(0, 70, picture)
            painter.end()
            picture = tall
    elif chara == 6 and picture.width() == picture.height():
        # Centre a square crop on the wide Final Smash canvas
        wide = QImage(512, 256, QImage.Format_ARGB32)
        wide.fill(Qt.transparent)
        painter = QPainter(wide)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(QRectF(128, 0, 256, 256), picture)
        painter.end()
        picture = wide
    elif chara == 6:
        picture = picture.scaled(512, 256, *smooth)
    if chara in (3, 4):
        # The game can stretch edge pixels outwards, so keep the edge clear
        picture = picture.convertToFormat(QImage.Format_ARGB32)
        painter = QPainter(picture)
        painter.setCompositionMode(QPainter.CompositionMode_Clear)
        w, h = picture.width(), picture.height()
        for edge in ((0, 0, w, 2), (0, h - 2, w, 2),
                     (0, 0, 2, h), (w - 2, 0, 2, h)):
            painter.fillRect(*edge, Qt.transparent)
        painter.end()
    out = Path(tempfile.mkdtemp()) / f"portrait_{chara}.png"
    return str(out) if picture.save(str(out)) else None


# Slate blue with announcer gold
STYLE = """
* { font-family: "Segoe UI"; font-size: 14px; color: #eef0f7; }
Window, QDialog, QMessageBox { background: #161a2b; }
QFrame#panel { background: #1f2438; border-radius: 14px; }
QLabel#title { font-family: "Bahnschrift"; font-size: 24px; font-weight: 600; }
QLabel#muted { color: #9aa1bd; }
QLineEdit, QPlainTextEdit, QComboBox, QListWidget {
    background: #141829; border: 1px solid #323957;
    border-radius: 8px; padding: 6px; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: #ffc53d; }
QComboBox QAbstractItemView { background: #1f2438; }
QListWidget::item { background: #272d46; border-radius: 8px;
    padding: 8px; margin: 3px; }
QListWidget::item:selected { background: #3a4270; }
QPushButton { background: #2b3150; border: 1px solid #2b3150;
    border-radius: 8px; padding: 8px 14px; }
QPushButton:hover { background: #363e66; }
QMenu { background: #1f2438; border: 1px solid #323957; }
QMenu::item { padding: 8px 18px; }
QMenu::item:selected { background: #363e66; }
QPushButton:focus { border-color: #ffc53d; }
QPushButton#nav { text-align: left; background: transparent; padding: 12px; }
QPushButton#nav:checked { background: #2b3150; border-left: 4px solid #ffc53d; }
QPushButton#chip { padding: 6px 0; min-width: 42px; }
QPushButton#chip:checked, QPushButton#primary {
    background: #ffc53d; color: #161a2b; font-weight: 700; }
"""


# The SSBUMM logo, stored here so the .exe needs no extra file
LOGO = (
    "iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAMAAABlApw1AAABfGlDQ1BJQ0MgUHJvZmlsZQ"
    "AAeJx1kc8rRFEUxz8zQyZGhIWFMmlYDflRExuLmRgKi5lRBpuZZ36o+fF6byZNtsp2ihIb"
    "vxb8BWyVtVJEStayJDZMz3kzaiRzbueez/3ee073ngvWUEpJ63WDkM7ktIDf61wILzobXn"
    "DQjZ023BFFV2eDkyFq2scdFjPe9Ju1ap/715pWYroCFrvwuKJqOeEp4Zm1nGrytnCHkoys"
    "CJ8KuzW5oPCtqUcr/GxyosJfJmuhgA+srcLOxC+O/mIlqaWF5eW40qm88nMf8yWOWGY+KL"
    "FHvAudAH68OJlmAh8ehhiT2UM/wwzIihr5g+X8ObKSq8isUkBjlQRJcrhFzUv1mMS46DEZ"
    "KQpm///2VY+PDFeqO7xQ/2QYb73QsAWlomF8HhpG6Qhsj3CRqeZnD2D0XfRiVXPtQ8sGnF"
    "1WtegOnG9C54Ma0SJlySZujcfh9QSaw9B+DY1LlZ797HN8D6F1+aor2N2DPjnfsvwNlcZn"
    "+4pjDowAAADAUExURaAAAAAAAABIFBMWFJsAAAAsDHQAAEkAAAA3Dy8AAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAORfNRcA"
    "AABAdFJOU/////////////8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAABZNTubAAADIElEQVR42u3cYXerIAyAYR0Uxv//w7e2tgUV"
    "Gmtw6blvPm3tTk8eUQsxbBjE4Yc0vuLyk8WYR7j+pcXwgx9FgGQWEGSA0dsU+CH+L4AAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEDxkVO8fvLf"
    "BXgm7POfvgZwS9WHGO8d8SnFGPzjdfuAKU0f0riINBm6ERQB17fX2c8GP/S6BagBphQr6X"
    "claAGu78WxGbGPQAngm4f/OQjeKmCxkeUWzq1e6iFQAazyd8/oLtAALPN3RXQW6ABSPf9S"
    "kCyeQouNUG4dxb3IGwSkdv6FQPskOg4oB8C9A0SDgPgu/0Jg8CJ+n38uUD6HDgOKe6gEEA"
    "wDnBMI4rcDkl2AcxJBBNDrLuScSCAuDhRxxveAEHDkNuo3Qu+bWAYQXsMhBOkg7ABUYp4L"
    "OZFAeAlUFnVZxDnKQkITUD9covzvgO1DIAS8jwYgQ0/uV1wTSGJAkJ3hPQA6kambg2AW0C"
    "xbvEIH4MY/i+H3GZcsqmttGyOQA372xswtXluhnWHAR/GbR22onWHAYXRVbRggi2FjdpJj"
    "y8NgF7A/CsylQF/ORJ/+RVYb60+H+ju+yBon+DSdzmZe+SzU8FRCWv1azKKSSYCvLj60Fj"
    "TZfDqGdOoILGbeckD943YsKZ/q5gneqSpxbEn5WNOLWy1Oq077nYv6RvxteV1W2BKUVc4e"
    "gbQLECgtUl7/5AHHV5TXZU9oTI+A5CGfvfK6H98L+nU/at5GRc+JzT2lFHQaLLol7D3obv"
    "WqrOoqwRxg+RHNdhv9f92rAvCNtWLvpi2dfqFQWe+uq+smG542BZXORZMtZxuXwWn567Vd"
    "CsYg2G273G68PCN/zdZj3zyNorfdenxvno6N9Dt1f2t2r98IGyWiFDv236tugJj3P6TiyW"
    "PnHRDKW1DmysijcPf4reMeFP1NQIt0e+8C6rMN60ilygTgxAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVYA/E/APuwxjlGWUYZ4AAAAASU"
    "VORK5CYII="
)


def logo():
    picture = QPixmap()
    picture.loadFromData(QByteArray.fromBase64(LOGO.encode()))
    return picture


def panel():
    frame = QFrame()
    frame.setObjectName("panel")
    return frame


def label(text, kind="muted"):
    widget = QLabel(text)
    widget.setObjectName(kind)
    widget.setWordWrap(True)
    return widget


def config():
    return QSettings("SmashSkinMaker", "SmashSkinMaker")


def search(folder, match, depth=5):
    """First path in folder, or a few levels down, that match() accepts."""
    for here, folders, files in os.walk(folder):
        found = match(Path(here), folders, files)
        if found:
            return str(found)
        if len(Path(here).relative_to(folder).parts) >= depth:
            folders.clear()
    return ""


def find_tool(here, folders, files):
    for name in ("ultimate_tex_cli.exe", "ultimate_tex_cli"):
        if name in files:
            return here / name


def find_game(here, folders, files):
    return here if "fighter" in folders else None


def tint(image, colour):
    """Recolour a texture, keeping its shading and transparency."""
    image = image.convertToFormat(QImage.Format_RGBA8888)
    data = bytearray(image.constBits())
    shade = bytes(data[1::4])  # green stands in for brightness
    for channel, value in enumerate(
            (colour.red(), colour.green(), colour.blue())):
        table = bytes(i * value // 255 for i in range(256))
        data[channel::4] = shade.translate(table)
    return QImage(data, image.width(), image.height(),
                  image.bytesPerLine(), image.format()).copy()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SSBUMM - Super Smash Bros Ultimate Mod Maker")
        self.resize(1100, 720)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setAcceptDrops(True)

        self.name = QLineEdit("My skin")
        self.author = QLineEdit()
        self.version = QLineEdit("1.0")
        self.fighter = QComboBox()
        self.fighter.addItems(list(FIGHTERS))
        self.slot = QComboBox()
        self.slot.addItems([f"c{i:02}" for i in range(8)])
        self.target = QComboBox()
        self.target.addItems([k for k, v in TARGETS.items() if v is not None])
        self.portraits = QListWidget()
        self.skins = QListWidget()
        self.music = QListWidget()
        self.portraits.setIconSize(QSize(96, 96))
        for widget in (self.portraits, self.skins):
            widget.setSelectionMode(QListWidget.ExtendedSelection)

        self.preview = QLineEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("Optional")
        self.preview.setClearButtonEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.preview)
        for text, action in (("Choose", self.pick_preview),
                             ("Clear", self.preview.clear)):
            button = QPushButton(text)
            button.clicked.connect(action)
            row.addWidget(button)

        use_crop = QPushButton("Use a crop")
        use_crop.clicked.connect(self.crop_as_preview)
        row.addWidget(use_crop)

        self.description = QPlainTextEdit()
        self.description.setFixedHeight(60)

        def button_row(*actions):
            box = QHBoxLayout()
            for text, action in actions:
                button = QPushButton(text)
                button.clicked.connect(action)
                box.addWidget(button)
            return box

        choice = QFormLayout()
        choice.addRow("Fighter", self.fighter)
        self.names = {}
        self.character = QLineEdit()
        self.character.setPlaceholderText("Optional")
        self.scope = QComboBox()
        self.scope.addItems(["This costume only", "Every costume"])
        self.character.textEdited.connect(self.store_name)
        for combo in (self.fighter, self.slot, self.scope):
            combo.currentTextChanged.connect(self.show_name)
        choice.addRow("Character name", self.character)
        choice.addRow("Name applies to", self.scope)

        # Left: page buttons
        side = panel()
        side.setFixedWidth(180)
        nav = QVBoxLayout(side)
        badge = QLabel()
        badge.setPixmap(logo().scaled(
            96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        badge.setAlignment(Qt.AlignCenter)
        nav.addWidget(badge)
        nav.addWidget(label("SSBUMM", "title"))
        self.tabs = QStackedWidget()
        pages = QButtonGroup(self)

        self.nav_buttons = []

        def add_page(title, page):
            number = self.tabs.addWidget(page)
            button = QPushButton(title)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setChecked(number == 0)
            button.clicked.connect(
                lambda: self.tabs.setCurrentIndex(number))
            pages.addButton(button)
            self.nav_buttons.append(button)
            nav.addWidget(button)

        for title, widget in (("Portraits", self.portraits),
                              ("Skin files", self.skins)):
            page = QWidget()
            box = QVBoxLayout(page)
            if widget is self.portraits:
                box.addWidget(self.target)
            box.addWidget(widget)
            box.addLayout(button_row(("Add files", self.pick),
                                     ("Remove selected", self.remove)))
            add_page(title, page)

        details = QWidget()
        form = QFormLayout(details)
        form.addRow("Mod name", self.name)
        form.addRow("Author", self.author)
        form.addRow("Version", self.version)
        form.addRow("Description", self.description)
        form.addRow("Preview picture", row)
        add_page("Mod details", details)
        settings_page = QWidget()
        options = QFormLayout(settings_page)
        self.tool_path = label("")
        self.game_path = label("")
        for title, shown, key, match in (
                ("Ultimate Tex", self.tool_path, "tex_tool", find_tool),
                ("Game files", self.game_path, "game_folder", find_game)):
            button = QPushButton(f"Choose a folder to search")
            button.clicked.connect(
                lambda _, k=key, m=match: self.locate(k, m))
            options.addRow(title, button)
            options.addRow("", shown)
        self.audio_paths = {}
        for title, key, names in (
                ("VGAudioCli", "vgaudio", ("VGAudioCli.exe",)),
                ("nus3audio", "nus3audio", ("nus3audio.exe",))):
            button = QPushButton("Choose a folder to search")
            button.clicked.connect(
                lambda _, k=key, n=names: self.locate(k, lambda here, d, f: next(
                    (here / x for x in n if x in f), None)))
            self.audio_paths[key] = label("")
            options.addRow(title, button)
            options.addRow("", self.audio_paths[key])
        self.startup = QComboBox()
        self.startup.addItems(["Show my mods", "Go straight to the editor"])
        self.startup.setCurrentIndex(int(config().value("classic", 0)))
        self.startup.currentIndexChanged.connect(
            lambda n: config().setValue("classic", n))
        options.addRow("At startup", self.startup)
        add_page("Settings", settings_page)
        page = QWidget()
        box = QVBoxLayout(page)
        box.addLayout(button_row(("Show this costume's textures",
                                  self.load_textures)))
        self.textures = QListWidget()
        self.textures.setViewMode(QListWidget.IconMode)
        self.textures.setResizeMode(QListWidget.Adjust)
        self.textures.setIconSize(QSize(96, 96))
        box.addWidget(self.textures)
        box.addLayout(button_row(("Recolour", self.recolour),
                                 ("Use my picture", self.swap_texture),
                                 ("Edit in another app", self.edit_texture)))
        add_page("Textures", page)
        songs = QWidget()
        box = QVBoxLayout(songs)
        box.addWidget(self.music)
        box.addLayout(button_row(("Add song", self.add_song),
                                 ("Remove selected", self.remove_song)))
        add_page("Music", songs)
        # A list from one costume must not be used for another
        self.fighter.currentTextChanged.connect(self.textures.clear)
        self.slot.currentTextChanged.connect(self.textures.clear)
        self.show_paths()
        nav.addStretch()
        new = QPushButton("My mods")
        new.clicked.connect(self.show_projects)
        nav.addWidget(new)
        nav.addLayout(button_row(("Open", self.open_project)))
        nav.addLayout(button_row(("Save", self.save_project),
                                 ("Save as", self.save_as)))

        # Middle: fighter, costume chips, then the current page
        top = panel()
        head = QVBoxLayout(top)
        head.addLayout(choice)
        chips = QHBoxLayout()
        slots = QButtonGroup(self)
        for number in range(8):
            chip = QPushButton(f"c{number:02}")
            chip.setObjectName("chip")
            chip.setCheckable(True)
            chip.setChecked(number == 0)
            chip.clicked.connect(
                lambda _, n=number: self.slot.setCurrentIndex(n))
            slots.addButton(chip, number)
            chips.addWidget(chip)
        self.slot.currentIndexChanged.connect(
            lambda n: slots.button(n).setChecked(True))
        choice.insertRow(1, "Costume slot", chips)
        body = panel()
        QVBoxLayout(body).addWidget(self.tabs)
        middle = QVBoxLayout()
        middle.addWidget(top)
        middle.addWidget(body, 1)

        # Right: what the mod will look like, and export
        card = panel()
        card.setFixedWidth(280)
        info = QVBoxLayout(card)
        self.card_image = label("")
        self.card_image.setAlignment(Qt.AlignCenter)
        self.card_image.setFixedHeight(146)
        self.card_name = label("", "title")
        self.card_info = label("")
        for widget in (self.card_image, self.card_name, self.card_info):
            info.addWidget(widget)
        info.addStretch()
        export = QPushButton("Export mod")
        export.setObjectName("primary")
        export.clicked.connect(self.export)
        info.addWidget(export)
        install = QPushButton("Install")
        menu = QMenu(install)
        menu.addAction("To SD card (Hekate or card reader)",
                       lambda: self.install(self.sd_card))
        menu.addAction("To emulator",
                       lambda: self.install(self.emulator))
        menu.addAction("ZIP (for DBI or MOSAIC)", self.export_zip)
        install.setMenu(menu)
        info.addWidget(install)

        layout = QHBoxLayout(self)
        for part in (side, middle, card):
            if part is middle:
                layout.addLayout(part, 1)
            else:
                layout.addWidget(part)

        for field in (self.name, self.author, self.version, self.preview):
            field.textChanged.connect(self.update_card)
        for widget in (self.portraits, self.skins, self.music):
            model = widget.model()
            for signal in (model.rowsInserted, model.rowsRemoved,
                           model.modelReset):
                signal.connect(self.update_card)
        self.update_card()
        self.choice = choice
        self.save_error = ""
        self.fresh()
        timer = QTimer(self)
        timer.timeout.connect(self.autosave)
        timer.start(30000)

    def show_paths(self):
        for shown, key in ((self.tool_path, "tex_tool"),
                           (self.game_path, "game_folder")):
            shown.setText(config().value(key, "") or "Not set")
        for key, shown in getattr(self, "audio_paths", {}).items():
            shown.setText(config().value(key, "") or "Not set")

    def locate(self, key, match):
        folder = QFileDialog.getExistingDirectory(self, "Folder to search")
        if not folder:
            return
        found = search(folder, match)
        if found:
            config().setValue(key, found)
            self.show_paths()
        else:
            QMessageBox.warning(self, "Not found",
                                "Nothing suitable was found in that folder.")

    def add_song(self):
        path = QFileDialog.getOpenFileName(
            self, "Your song", "", "Songs (*.wav *.nus3audio)")[0]
        if not path:
            return
        game = config().value("game_folder", "")
        folder = Path(game) / "stream;" / "sound" / "bgm" if game else None
        song = ""
        if folder and folder.is_dir():
            song = Path(QFileDialog.getOpenFileName(
                self, "Which game song should it replace?", str(folder),
                "Game songs (bgm_*.nus3audio)")[0]).stem
        else:
            song = QInputDialog.getText(
                self, "Which game song?",
                "Song file name, such as bgm_crs01_menu")[0].strip()
            song = song.removesuffix(".nus3audio")
        if not song:
            return
        if not (song.startswith("bgm_") and song.replace("_", "").isalnum()):
            QMessageBox.warning(self, "Not a song name",
                                "Game song names start with bgm_.")
            return
        start = 0.0
        if path.lower().endswith(".wav"):
            start, ok = QInputDialog.getDouble(
                self, "Loop", "Loop back to (seconds):", 0, 0, 3600, 3)
            if not ok:
                return
        for row in reversed(range(self.music.count())):
            if self.music.item(row).data(Qt.UserRole)[2] == song:
                self.music.takeItem(row)
        self.add_item("Music", path, path, "bgm", song, start)

    def remove_song(self):
        for item in self.music.selectedItems():
            self.music.takeItem(self.music.row(item))

    def load_textures(self):
        game = config().value("game_folder", "")
        tool = config().value("tex_tool", "")
        if not Path(tool).is_file() or not game:
            QMessageBox.warning(self, "Set up first",
                                "Choose Ultimate Tex and game files in Settings.")
            return
        folder = (Path(game) / "fighter" / FIGHTERS[self.fighter.currentText()]
                  / "model" / "body" / self.slot.currentText())
        self.textures.clear()
        previews, failed = Path(tempfile.mkdtemp()), 0
        QApplication.setOverrideCursor(Qt.WaitCursor)
        for source in sorted(folder.glob("*.nutexb")):
            png = previews / f"{source.stem}.png"
            try:
                subprocess.run([tool, str(source), str(png)],
                               check=True, capture_output=True)
            except (OSError, subprocess.CalledProcessError):
                failed += 1
                continue
            item = QListWidgetItem(QIcon(str(png)), source.stem)
            item.setData(Qt.UserRole, str(png))
            self.textures.addItem(item)
        QApplication.restoreOverrideCursor()
        if not self.textures.count() or failed:
            QMessageBox.warning(
                self, "Textures",
                f"{self.textures.count()} loaded, {failed} failed.\n{folder}")

    def working_copy(self):
        """An editable PNG of the selected texture, named like the original."""
        item = self.textures.currentItem()
        if not item:
            QMessageBox.warning(self, "No texture", "Select a texture first.")
            return None
        documents = QStandardPaths.writableLocation(
            QStandardPaths.DocumentsLocation)
        copy = (Path(documents) / "SSBUMM" / "textures"
                / FIGHTERS[self.fighter.currentText()]
                / self.slot.currentText() / f"{item.text()}.png")
        try:
            copy.parent.mkdir(parents=True, exist_ok=True)
            if not copy.exists():
                shutil.copy2(item.data(Qt.UserRole), copy)
        except OSError as error:
            QMessageBox.critical(self, "Cannot copy texture", str(error))
            return None
        return copy

    def use_texture(self, copy, picture=None):
        if picture is not None:
            if not picture.save(str(copy)):
                QMessageBox.warning(self, "Cannot save", str(copy))
                return
            self.textures.currentItem().setIcon(
                QIcon(QPixmap.fromImage(picture)))
        who, slot = self.fighter.currentText(), self.slot.currentText()
        if [str(copy), None, who, slot] not in self.entries():
            self.add_item("In-match skin", str(copy), str(copy), None,
                          who, slot)

    def recolour(self):
        copy = self.working_copy()
        if not copy:
            return
        colour = QColorDialog.getColor(parent=self)
        if colour.isValid():
            # Start from the original, so colours do not pile up
            original = self.textures.currentItem().data(Qt.UserRole)
            self.use_texture(copy, tint(QImage(original), colour))

    def swap_texture(self):
        copy = self.working_copy()
        if not copy:
            return
        path = QFileDialog.getOpenFileName(
            self, "Your picture", "", "Pictures (*.png *.jpg *.jpeg)")[0]
        if not path:
            return
        picture = QImage(path)
        if picture.isNull():
            QMessageBox.warning(self, "Cannot open picture", path)
            return
        size = QImage(self.textures.currentItem().data(Qt.UserRole)).size()
        self.use_texture(copy, picture.scaled(
            size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))

    def edit_texture(self):
        copy = self.working_copy()
        if copy:
            self.use_texture(copy)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(copy)))

    def recent(self):
        saved = json.loads(config().value("recent", "[]"))
        # Write every path the same way, so one file is listed only once
        paths = dict.fromkeys(str(Path(p)) for p in saved)
        return [p for p in paths if Path(p).is_file()]

    def remember(self, path):
        path = str(Path(path))
        paths = [path] + [p for p in self.recent() if p != path]
        config().setValue("recent", json.dumps(paths[:15]))

    def discard_ok(self):
        return self.autosave() or QMessageBox.question(
            self, "Could not autosave", "Continue and lose your changes?"
        ) == QMessageBox.Yes

    def new_mod(self):
        self.name.setText("My skin")
        for field in (self.author, self.preview, self.description):
            field.clear()
        self.version.setText("1.0")
        self.names = {}
        self.show_name()
        self.portraits.clear()
        self.skins.clear()
        self.music.clear()
        self.textures.clear()
        self.nav_buttons[0].click()
        self.fresh()

    def show_projects(self):
        """Pick which mod to work on."""
        dialog = QDialog(self)
        dialog.setWindowTitle("My mods")
        dialog.resize(640, 420)
        box = QVBoxLayout(dialog)
        box.addWidget(label("Which mod do you want to work on?", "title"))
        projects = QListWidget()
        for path in self.recent():
            item = QListWidgetItem(f"{Path(path).stem}\n{path}")
            item.setData(Qt.UserRole, path)
            projects.addItem(item)
        if not projects.count():
            box.addWidget(label("Saved mods will appear here."))
        box.addWidget(projects)

        def open_item(item):
            if item and self.discard_ok():
                self.open_project(item.data(Qt.UserRole))
                dialog.accept()

        def create():
            if self.discard_ok():
                self.new_mod()
                dialog.accept()

        def browse():
            if self.discard_ok() and self.open_project():
                dialog.accept()

        def forget():
            item = projects.currentItem()
            if not item or not item.isSelected():
                return
            if QMessageBox.question(
                    dialog, "Remove from list?",
                    "Take this mod off the list? Its files are not deleted."
            ) != QMessageBox.Yes:
                return
            path = item.data(Qt.UserRole)
            config().setValue("recent", json.dumps(
                [p for p in self.recent() if p != path]))
            projects.takeItem(projects.row(item))

        projects.itemDoubleClicked.connect(open_item)
        buttons = QHBoxLayout()
        for text, action in (
                ("New mod", create),
                ("Open selected", lambda: open_item(projects.currentItem())),
                ("Browse", browse),
                ("Remove selected", forget),
                ("Just the editor", dialog.reject)):
            button = QPushButton(text)
            button.clicked.connect(action)
            buttons.addWidget(button)
        box.addLayout(buttons)
        dialog.exec()

    def update_card(self, *_):
        picture = QPixmap(self.preview.text())
        if picture.isNull():
            self.card_image.setText("No preview picture yet")
        else:
            self.card_image.setPixmap(picture.scaled(
                250, 146, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.card_name.setText(self.name.text() or "Unnamed mod")
        self.card_info.setText(
            f"Version {self.version.text()}\n"
            f"Author: {self.author.text() or 'not set'}\n"
            f"Portraits: {self.portraits.count()}\n"
            f"Skin files: {self.skins.count()}\n"
            f"Songs: {self.music.count()}")

    def items(self):
        return [w.item(i) for w in (self.portraits, self.skins, self.music)
                for i in range(w.count())]

    def store_name(self, text):
        self.names[self.name_key()] = text

    def name_key(self):
        slot = ("all" if self.scope.currentIndex() == 1
                else self.slot.currentText())
        return f"{self.fighter.currentText()}|{slot}"

    def show_name(self, _=None):
        self.character.setText(self.names.get(self.name_key(), ""))

    def allow_conflicts(self, found):
        return QMessageBox.question(
            self, "Mods overlap",
            "These mods change the same things:\n\n"
            + "\n".join(found[:8]) + "\n\nExport anyway?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No) == QMessageBox.Yes

    def entries(self):
        return [item.data(Qt.UserRole) for item in self.items()]

    def add(self, paths):
        tab = self.tabs.currentIndex()
        if tab >= 2:
            return
        label = self.target.currentText() if tab == 0 else "In-match skin"
        target = TARGETS[label]
        allowed = ALLOWED if target is None else {".png"}
        who, slot = self.fighter.currentText(), self.slot.currentText()
        for p in paths:
            if Path(p).suffix.lower() not in allowed:
                continue
            if target is None:
                if [p, None, who, slot] not in self.entries():
                    self.add_item(label, p, p, None, who, slot)
                continue
            cropped = crop(self, p, target, label)
            if cropped is None:
                continue
            picture, chosen = cropped
            for name, chara in TARGETS.items():
                if chara in chosen:
                    out = save_portrait(picture, chara, FIGHTERS[who])
                    if out:
                        self.replace_portrait(chara, who, slot)
                        self.add_item(name, p, out, chara, who, slot)

    def add_item(self, label, shown, path, chara, who, slot):
        item = QListWidgetItem(f"{who} {slot}  |  {label}  |  {shown}")
        item.setData(Qt.UserRole, [path, chara, who, slot])
        item.setData(Qt.UserRole + 1, [label, shown])
        if chara == "bgm":
            item.setText(f"{who}  |  loops from {slot}s  |  {shown}")
            self.music.addItem(item)
            return
        if chara is not None:
            item.setIcon(QIcon(path))
        (self.skins if chara is None else self.portraits).addItem(item)

    def replace_portrait(self, chara, who, slot):
        for row in reversed(range(self.portraits.count())):
            data = self.portraits.item(row).data(Qt.UserRole)
            if data[1:] == [chara, who, slot]:
                self.portraits.takeItem(row)

    def pick(self):
        kinds = {".png"} if self.tabs.currentIndex() == 0 else ALLOWED
        pattern = " ".join(f"*{e}" for e in sorted(kinds))
        self.add(QFileDialog.getOpenFileNames(
            self, "Add files", "", f"Files ({pattern})")[0])

    def remove(self):
        for widget in (self.portraits, self.skins):
            if widget.isVisible():
                for item in widget.selectedItems():
                    widget.takeItem(widget.row(item))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add([u.toLocalFile() for u in event.mimeData().urls()])

    def names_ok(self, files):
        if all(entry[1] is not None for entry in files):
            return True
        settings = QSettings("SmashSkinMaker", "SmashSkinMaker")
        game = settings.value("game_folder", "")
        if not game or not (Path(game) / "fighter").is_dir():
            game = QFileDialog.getExistingDirectory(
                self, "Extracted game files: the folder that contains 'fighter'")
            if game and (Path(game) / "fighter").is_dir():
                settings.setValue("game_folder", game)
            else:
                return QMessageBox.question(
                    self, "Names not checked",
                    "No game files selected. Export without checking?"
                ) == QMessageBox.Yes
        unknown = unknown_names(Path(game), files)
        if not unknown:
            return True
        return QMessageBox.question(
            self, "Names not found",
            "The game may ignore these files:\n\n" + "\n".join(unknown[:8])
            + f"\n\n{len(unknown)} in total. Export anyway?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        ) == QMessageBox.Yes

    def pick_preview(self):
        path = QFileDialog.getOpenFileName(
            self, "Preview picture", "",
            "Pictures (*.png *.jpg *.jpeg *.webp)")[0]
        if path:
            self.preview.setText(path)

    def crop_as_preview(self):
        # The selected portrait if there is one, otherwise the first
        items = self.portraits.selectedItems() + [
            self.portraits.item(i) for i in range(self.portraits.count())]
        if items:
            self.preview.setText(items[0].data(Qt.UserRole)[0])
        else:
            QMessageBox.warning(self, "No crop yet", "Add a portrait first.")

    def state(self):
        """Everything a project holds, to tell when something changed."""
        return json.dumps([
            self.name.text(), self.author.text(), self.version.text(),
            self.description.toPlainText(), self.preview.text(), self.names,
            self.fighter.currentText(), self.slot.currentText(),
            self.entries()])

    def write_project(self, path):
        folder = path.parent / f"{path.stem}_files"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)

            def keep(source, filename):
                folder.mkdir(exist_ok=True)
                data = Path(source).read_bytes()
                (folder / filename).write_bytes(data)
                return str((folder / filename).relative_to(path.parent))

            entries = []
            for item in self.items():
                source, chara, who, slot = item.data(Qt.UserRole)
                label, shown = item.data(Qt.UserRole + 1)
                if isinstance(chara, int):  # cropped pictures are temporary
                    source = keep(
                        source,
                        f"portrait_{FIGHTERS[who]}_{slot}_{chara}.png")
                entries.append([label, shown, source, chara, who, slot])
            preview = self.preview.text()
            if preview:
                preview = keep(preview, f"preview{Path(preview).suffix}")
            # Write beside the file first, so a crash cannot truncate it
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps({
                "name": self.name.text(), "author": self.author.text(),
                "fighter": self.fighter.currentText(),
                "slot": self.slot.currentText(), "files": entries,
                "names": self.names, "preview": preview,
                "version": self.version.text(),
                "description": self.description.toPlainText(),
            }, indent=2), encoding="utf-8")
            temporary.replace(path)
        except OSError as error:
            self.save_error = str(error)
            return False
        self.saved = self.state()
        self.remember(path)
        return True

    def save_project(self):
        if not self.project:
            return self.save_as()
        if not self.write_project(self.project):
            QMessageBox.critical(self, "Could not save", self.save_error)
        self.show_title()

    def save_as(self):
        path = QFileDialog.getSaveFileName(
            self, "Save project", "", "Skin project (*.json)")[0]
        if not path:
            return
        path = Path(path).with_suffix(".json")
        if self.write_project(path):
            self.project = path
        else:
            QMessageBox.critical(self, "Could not save", self.save_error)
        self.show_title()

    def drafts(self):
        documents = QStandardPaths.writableLocation(
            QStandardPaths.DocumentsLocation)
        return Path(documents) / "SSBUMM" / "drafts"

    def autosave(self):
        """Save quietly. Returns False only if unsaved work could be lost."""
        if self.state() == self.saved:
            return True
        path = self.project or self.draft
        if not path:  # never saved: keep it as a draft
            path = self.draft = (
                self.drafts() / f"draft {time.strftime('%Y-%m-%d %H%M%S')}.json")
        done = self.write_project(path)
        self.show_title("" if done else " (autosave failed)")
        return done

    def show_title(self, note=""):
        current = self.project.stem if self.project else "not saved yet"
        self.setWindowTitle(
            f"SSBUMM - Super Smash Bros Ultimate Mod Maker - {current}{note}")

    def fresh(self, project=None, draft=None):
        """Remember what is on screen as unchanged."""
        self.project, self.draft = project, draft
        self.saved = self.state()
        self.show_title()

    def closeEvent(self, event):
        if self.autosave() or QMessageBox.question(
                self, "Could not autosave", "Close and lose your changes?"
        ) == QMessageBox.Yes:
            event.accept()
        else:
            event.ignore()

    def open_project(self, path=None):
        path = path or QFileDialog.getOpenFileName(
            self, "Open project", "", "Skin project (*.json)")[0]
        if not path:
            return
        if not self.discard_ok():
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            entries, missing = [], []
            for label, shown, source, chara, *place in data["files"]:
                # Older projects had one fighter and slot for everything
                who, slot = place or (data["fighter"], data["slot"])
                if chara != "bgm" and who not in FIGHTERS:
                    raise ValueError(f"Unknown fighter: {who}")
                if isinstance(chara, int):
                    source = str(Path(path).parent / source)
                if Path(source).is_file():
                    entries.append((label, shown, source, chara, who, slot))
                else:
                    missing.append(source)
            values = [data[k] for k in ("name", "author", "fighter", "slot")]
        except (OSError, ValueError, KeyError, TypeError) as error:
            QMessageBox.critical(self, "Could not open", str(error))
            return
        name, author, fighter, slot = values
        self.name.setText(name)
        self.author.setText(author)
        self.fighter.setCurrentText(fighter)
        self.slot.setCurrentText(slot)
        preview = data.get("preview", "")
        if preview:
            preview = str(Path(path).parent / preview)
        self.preview.setText(preview)
        saved = {k if "|" in k else f"{k}|all": v
                 for k, v in data.get("names", {}).items()}
        self.names = {k: v for k, v in saved.items()
                      if k.split("|")[0] in FIGHTERS}
        self.show_name()
        self.version.setText(data.get("version", "1.0"))
        self.description.setPlainText(data.get("description", ""))
        self.portraits.clear()
        self.skins.clear()
        self.music.clear()
        for entry in entries:
            self.add_item(*entry)
        if missing:
            QMessageBox.warning(self, "Missing files", "\n".join(missing))
        self.remember(path)
        opened = Path(path)
        if opened.parent == self.drafts():
            self.fresh(draft=opened)
        else:
            self.fresh(project=opened)
        if missing:  # do not autosave over the file and forget these
            self.project = self.draft = None
            self.show_title()
        return True

    def sd_card(self):
        """The mods folder on a connected card that has Atmosphere."""
        cards = [f"{d}:/" for d in string.ascii_uppercase
                 if Path(f"{d}:/atmosphere").is_dir()]
        if len(cards) == 1:
            card = cards[0]
        elif cards:
            card, ok = QInputDialog.getItem(
                self, "Which card?", "Drive:", cards, 0, False)
            if not ok:
                return None
        else:
            card = QFileDialog.getExistingDirectory(
                self, "No card found. Select the SD card's drive")
        return Path(card) / "ultimate" / "mods" if card else None

    def emulator(self):
        folder = config().value("emulator_sd", "")
        if not Path(folder).is_dir():
            folder = QFileDialog.getExistingDirectory(
                self, "Select your emulator's SD card folder")
            if folder:
                config().setValue("emulator_sd", folder)
        return Path(folder) / "ultimate" / "mods" if folder else None

    def install(self, find):
        mods = find()
        if not mods:
            return
        try:
            mods.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.critical(self, "Cannot install", str(error))
            return
        self.export(mods)

    def export_zip(self):
        target = QFileDialog.getSaveFileName(
            self, "Save ZIP", f"{self.name.text()}.zip", "ZIP (*.zip)")[0]
        if not target:
            return
        with tempfile.TemporaryDirectory() as tmp:
            mod = self.export(Path(tmp), quiet=True)
            if not mod:
                return
            try:
                archive = shutil.make_archive(
                    str(Path(target).with_suffix("")), "zip", tmp, mod.name)
            except OSError as error:
                QMessageBox.critical(self, "Cannot save ZIP", str(error))
                return
        QMessageBox.information(self, "ZIP ready", archive)

    def export(self, parent=None, quiet=False):
        name = "".join(c for c in self.name.text()
                       if c.isalnum() or c in " -_").strip()
        files = self.entries()
        names = {k: v.strip() for k, v in self.names.items() if v.strip()}
        if {"Popo", "Nana"} & {k.split("|")[0] for k in names}:
            QMessageBox.warning(self, "Name not supported",
                                "Ice Climbers cannot be renamed yet.")
            return
        if not name or not (files or names):
            QMessageBox.warning(self, "Not ready",
                                "Enter a mod name and add at least one file.")
            return
        if not self.names_ok(files):
            return
        tool = None
        if any(e[0].lower().endswith(".png") for e in files):
            tool = config().value("tex_tool", "")
            if not Path(tool).is_file():
                tool = (shutil.which("ultimate_tex_cli")
                        or QFileDialog.getOpenFileName(
                            self, "Find ultimate_tex_cli")[0])
            if tool:
                config().setValue("tex_tool", tool)
                self.show_paths()
            if not tool:
                return
        parent = parent or QFileDialog.getExistingDirectory(self, "Export to")
        if not parent:
            return
        dest = Path(parent) / name
        if dest.exists():
            # Only ever replace something that looks like a mod
            if not (dest / "info.toml").is_file():
                QMessageBox.warning(
                    self, "Folder exists",
                    "That folder is not a mod. Change the mod name.")
                return
            if QMessageBox.question(
                    self, "Replace mod?",
                    f"'{name}' already exists. Are you sure you want to "
                    "replace it? Everything in the old folder is removed.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No) != QMessageBox.Yes:
                return
        info = {"display_name": self.name.text(),
                "authors": self.author.text(),
                "version": self.version.text().strip() or "1.0",
                "category": "Fighter",
                "description": self.description.toPlainText()}
        try:
            if not build_mod(dest, files, info, tool, self.preview.text(),
                             names, self.allow_conflicts):
                return
        except subprocess.CalledProcessError as error:
            detail = error.stderr.decode(errors="replace")
            QMessageBox.critical(self, "Conversion failed", detail)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Export failed", str(error))
        else:
            if not quiet:
                QMessageBox.information(
                    self, "Done", f"Your mod is in:\n{dest}")
            return dest


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(logo()))
    window = Window()
    window.show()
    if window.startup.currentIndex() == 0:
        window.show_projects()
    sys.exit(app.exec())
