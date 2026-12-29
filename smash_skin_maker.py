"""Smash Ultimate skin mod maker (first version).

Setup: pip install PySide6
For PNG textures, also get ultimate_tex_cli:
https://github.com/ScanMountGoat/ultimate_tex/releases
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QWidget,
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


def build_mod(dest, files, info, tex_tool, preview=""):
    """Build into a temporary folder, so a failed export leaves nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "mod"
        used = set()
        for path, chara, who, slot in files:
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
        if not dest.exists():
            shutil.copytree(root, dest)
            return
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


def save_portrait(picture, chara):
    if chara == 4:  # the in-battle face icon is small
        picture = picture.scaled(128, 128, Qt.IgnoreAspectRatio,
                                 Qt.SmoothTransformation)
    elif chara == 6 and picture.width() == picture.height():
        # Centre a square crop on the wide Final Smash canvas
        wide = QImage(512, 256, QImage.Format_ARGB32)
        wide.fill(Qt.transparent)
        painter = QPainter(wide)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(QRectF(128, 0, 256, 256), picture)
        painter.end()
        picture = wide
    out = Path(tempfile.mkdtemp()) / f"portrait_{chara}.png"
    return str(out) if picture.save(str(out)) else None


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smash Skin Maker")
        self.resize(600, 650)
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
        choice.addRow("Costume slot", self.slot)

        self.tabs = QTabWidget()
        for title, widget in (("Portraits", self.portraits),
                              ("Skin files", self.skins)):
            page = QWidget()
            box = QVBoxLayout(page)
            if widget is self.portraits:
                box.addWidget(self.target)
            box.addWidget(widget)
            box.addLayout(button_row(("Add files", self.pick),
                                     ("Remove selected", self.remove)))
            self.tabs.addTab(page, title)

        details = QWidget()
        form = QFormLayout(details)
        form.addRow("Mod name", self.name)
        form.addRow("Author", self.author)
        form.addRow("Version", self.version)
        form.addRow("Description", self.description)
        form.addRow("Preview picture", row)
        self.tabs.addTab(details, "Mod details")

        layout = QVBoxLayout(self)
        layout.addLayout(choice)
        layout.addWidget(self.tabs)
        layout.addLayout(button_row(("Open project", self.open_project),
                                    ("Save project", self.save_project),
                                    ("Export mod", self.export)))

    def items(self):
        return [w.item(i) for w in (self.portraits, self.skins)
                for i in range(w.count())]

    def entries(self):
        return [item.data(Qt.UserRole) for item in self.items()]

    def add(self, paths):
        tab = self.tabs.currentIndex()
        if tab == 2:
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
                    out = save_portrait(picture, chara)
                    if out:
                        self.replace_portrait(chara, who, slot)
                        self.add_item(name, p, out, chara, who, slot)

    def add_item(self, label, shown, path, chara, who, slot):
        item = QListWidgetItem(f"{who} {slot}  |  {label}  |  {shown}")
        item.setData(Qt.UserRole, [path, chara, who, slot])
        item.setData(Qt.UserRole + 1, [label, shown])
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

    def save_project(self):
        path = QFileDialog.getSaveFileName(
            self, "Save project", "", "Skin project (*.json)")[0]
        if not path:
            return
        path = Path(path).with_suffix(".json")
        folder = path.parent / f"{path.stem}_files"
        try:
            entries = []
            for item in self.items():
                source, chara, who, slot = item.data(Qt.UserRole)
                label, shown = item.data(Qt.UserRole + 1)
                if chara is not None:
                    # Cropped pictures are temporary, so keep a copy
                    folder.mkdir(exist_ok=True)
                    copy = folder / f"portrait_{FIGHTERS[who]}_{slot}_{chara}.png"
                    data = Path(source).read_bytes()
                    copy.write_bytes(data)
                    source = str(copy.relative_to(path.parent))
                entries.append([label, shown, source, chara, who, slot])
            preview = self.preview.text()
            if preview:
                folder.mkdir(exist_ok=True)
                copy = folder / f"preview{Path(preview).suffix}"
                data = Path(preview).read_bytes()
                copy.write_bytes(data)
                preview = str(copy.relative_to(path.parent))
            path.write_text(json.dumps({
                "name": self.name.text(), "author": self.author.text(),
                "fighter": self.fighter.currentText(),
                "slot": self.slot.currentText(), "files": entries,
                "preview": preview, "version": self.version.text(),
                "description": self.description.toPlainText(),
            }, indent=2), encoding="utf-8")
        except OSError as error:
            QMessageBox.critical(self, "Could not save", str(error))

    def open_project(self):
        path = QFileDialog.getOpenFileName(
            self, "Open project", "", "Skin project (*.json)")[0]
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            entries, missing = [], []
            for label, shown, source, chara, *place in data["files"]:
                # Older projects had one fighter and slot for everything
                who, slot = place or (data["fighter"], data["slot"])
                if who not in FIGHTERS:
                    raise ValueError(f"Unknown fighter: {who}")
                if chara is not None:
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
        self.version.setText(data.get("version", "1.0"))
        self.description.setPlainText(data.get("description", ""))
        self.portraits.clear()
        self.skins.clear()
        for entry in entries:
            self.add_item(*entry)
        if missing:
            QMessageBox.warning(self, "Missing files", "\n".join(missing))

    def export(self):
        name = "".join(c for c in self.name.text()
                       if c.isalnum() or c in " -_").strip()
        files = self.entries()
        if not name or not files:
            QMessageBox.warning(self, "Not ready",
                                "Enter a mod name and add at least one file.")
            return
        if not self.names_ok(files):
            return
        tool = None
        if any(e[0].lower().endswith(".png") for e in files):
            tool = shutil.which("ultimate_tex_cli") or QFileDialog.getOpenFileName(
                self, "Find ultimate_tex_cli")[0]
            if not tool:
                return
        parent = QFileDialog.getExistingDirectory(self, "Export to")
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
            build_mod(dest, files, info, tool,
                      self.preview.text())
        except subprocess.CalledProcessError as error:
            detail = error.stderr.decode(errors="replace")
            QMessageBox.critical(self, "Texture conversion failed", detail)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Export failed", str(error))
        else:
            QMessageBox.information(
                self, "Exported",
                f"Copy this folder to ultimate/mods on your SD card:\n{dest}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    sys.exit(app.exec())
