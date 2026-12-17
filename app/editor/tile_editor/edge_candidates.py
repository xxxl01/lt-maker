from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox,
                             QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                             QPushButton, QToolButton, QVBoxLayout, QWidget)

from app.constants import TILEWIDTH, TILEHEIGHT
from app.data.resources.resources import RESOURCES
from app.editor.tile_editor.edge_matching import DIRECTIONS, EdgeTile, make_tile, rank_candidates


class TileEdgeIndex:
    """Caches descriptors by image version; no project files or resource data change."""
    def __init__(self):
        self.cache = {}

    def tiles(self, tileset):
        if not tileset.pixmap:
            tileset.set_pixmap(QPixmap(tileset.full_path))
        if tileset.pixmap.isNull():
            return {}
        key = int(tileset.pixmap.cacheKey())
        cached = self.cache.get(tileset.nid)
        if cached and cached[0] == key:
            return cached[1]
        image = QImage(tileset.pixmap.size(), QImage.Format_RGB32)
        image.fill(Qt.black)
        painter = QPainter(image)
        painter.drawPixmap(0, 0, tileset.pixmap)
        painter.end()
        image = image.convertToFormat(QImage.Format_RGB888)
        # Keep image alive while reading its pixel buffer.
        data = image.constBits().asstring(image.sizeInBytes())
        stride = image.bytesPerLine()
        result = {}
        # Blank slots and repeated metatiles need their descriptors computed once.
        by_pixels = {}
        for y in range(tileset.height):
            for x in range(tileset.width):
                pixels = b''.join(data[(y * TILEHEIGHT + row) * stride + x * TILEWIDTH * 3:
                                      (y * TILEHEIGHT + row) * stride + (x + 1) * TILEWIDTH * 3]
                                  for row in range(TILEHEIGHT))
                template = by_pixels.get(pixels)
                if template is None:
                    template = make_tile(tileset.nid, (x, y), pixels)
                    by_pixels[pixels] = template
                result[(x, y)] = EdgeTile(tileset.nid, (x, y), pixels, template.blank, template.edges)
        self.cache[tileset.nid] = key, result
        return result


class EdgeCandidatePanel(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.index = TileEdgeIndex()
        self.reference_pos = None
        self.reference = None
        self.direction = 'E'
        self.matches = []

        layout = QVBoxLayout(self)
        self.instruction = QLabel('开启工具栏“候选块”，再点击左侧地图上的格子。')
        self.instruction.setWordWrap(True)
        layout.addWidget(self.instruction)
        directions = QHBoxLayout()
        self.direction_group = QButtonGroup(self)
        self.direction_buttons = {}
        for direction, label in [('N', '↑ 上'), ('W', '← 左'), ('E', '→ 右'), ('S', '↓ 下')]:
            button = QToolButton(self)
            button.setText(label)
            button.setCheckable(True)
            button.setChecked(direction == self.direction)
            self.direction_group.addButton(button)
            self.direction_buttons[direction] = button
            button.clicked.connect(lambda checked, d=direction: self.set_direction(d))
            directions.addWidget(button)
        layout.addLayout(directions)
        options = QHBoxLayout()
        self.method = QComboBox(self)
        for text, value in [('混合边缘匹配', 'hybrid'), ('原始 RGB', 'raw'), ('平滑颜色', 'smooth')]:
            self.method.addItem(text, value)
        self.count = QComboBox(self)
        for count in (24, 48, 96):
            self.count.addItem(str(count), count)
        options.addWidget(self.method)
        options.addWidget(QLabel('数量'))
        options.addWidget(self.count)
        layout.addLayout(options)
        self.skip_blank = QCheckBox('排除近黑占位块（相同图像始终去重）', self)
        self.skip_blank.setChecked(True)
        layout.addWidget(self.skip_blank)
        self.preview = QLabel(self)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(96)
        layout.addWidget(self.preview)
        self.status = QLabel('候选来源：当前地图已加载的全部素材。')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.results = QListWidget(self)
        self.results.setViewMode(QListWidget.IconMode)
        self.results.setResizeMode(QListWidget.Adjust)
        self.results.setMovement(QListWidget.Static)
        self.results.setSelectionMode(QAbstractItemView.SingleSelection)
        self.results.setIconSize(QSize(96, 64))
        self.results.setGridSize(QSize(116, 100))
        self.results.setWordWrap(True)
        self.results.setTextElideMode(Qt.ElideNone)
        layout.addWidget(self.results, 1)
        actions = QHBoxLayout()
        self.brush_button = QPushButton('用作画笔', self)
        self.place_button = QPushButton('放到相邻格', self)
        self.place_button.setToolTip('替换所选图层中该方向的相邻格，可撤销')
        actions.addWidget(self.brush_button)
        actions.addWidget(self.place_button)
        layout.addLayout(actions)
        self.method.currentIndexChanged.connect(self.refresh)
        self.count.currentIndexChanged.connect(self.refresh)
        self.skip_blank.toggled.connect(self.refresh)
        self.results.currentRowChanged.connect(self.show_preview)
        self.results.itemDoubleClicked.connect(self.use_as_brush)
        self.brush_button.clicked.connect(self.use_as_brush)
        self.place_button.clicked.connect(self.place_candidate)
        self.update_actions()

    def set_direction(self, direction):
        self.direction = direction
        self.direction_buttons[direction].setChecked(True)
        self.refresh()
        self.editor.view.update_view()

    def target_pos(self):
        if self.reference_pos is None:
            return None
        dx, dy = DIRECTIONS[self.direction]
        return self.reference_pos[0] + dx, self.reference_pos[1] + dy

    def inspect(self, pos):
        self.reference_pos = pos
        self.refresh()

    def refresh(self, *args):
        if self.reference_pos is not None:
            self.status.setText('正在检索…首次使用会建立素材索引。')
            self.status.repaint()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self._refresh()
        finally:
            QApplication.restoreOverrideCursor()

    def _refresh(self):
        self.reference = None
        self.matches = []
        self.results.clear()
        if self.reference_pos is None or not self.editor.current.check_bounds(self.reference_pos):
            self.preview.clear()
            self.status.setText('候选来源：当前地图已加载的全部素材。')
            self.update_actions()
            return
        sprite = self.editor.view.get_tile_sprite(self.reference_pos)
        sheet = RESOURCES.tilesets.get(sprite.tileset_nid) if sprite else None
        if sheet:
            self.reference = self.index.tiles(sheet).get(sprite.tileset_position)
        if self.reference is None:
            self.preview.clear()
            self.status.setText('这个格子没有可用的可见图块，请点击其他格子。')
            self.update_actions()
            return
        self.instruction.setText('基准：地图 (%d, %d) · %s (%d, %d)' % (
            *self.reference_pos, self.reference.tileset_nid, *self.reference.position))
        candidates = []
        for nid in dict.fromkeys(self.editor.current.tilesets):
            tileset = RESOURCES.tilesets.get(nid)
            if tileset:
                candidates.extend(self.index.tiles(tileset).values())
        self.matches = rank_candidates(self.reference, candidates, self.direction,
                                       method=self.method.currentData(), skip_blank=self.skip_blank.isChecked(),
                                       limit=self.count.currentData())
        for match in self.matches:
            item = QListWidgetItem(QIcon(self.pair_pixmap(match, 3)), '%.2f\n(%d, %d)' % (
                match.score, *match.tile.position))
            item.setToolTip('%s (%d, %d)\n距离 %.2f · RGB %.2f · 平滑 %.2f · 梯度 %.2f' % (
                match.tile.tileset_nid, *match.tile.position, match.score, match.raw, match.smooth, match.gradient))
            item.setTextAlignment(Qt.AlignCenter)
            item.setSizeHint(QSize(112, 96))
            self.results.addItem(item)
        self.status.setText('全部已加载素材 · %d 个去重候选 · 距离越小越接近' % len(self.matches))
        if self.matches:
            self.results.setCurrentRow(0)
        else:
            self.preview.clear()
        self.update_actions()

    def pair_pixmap(self, match, scale):
        vertical = self.direction in ('N', 'S')
        pair = QPixmap(TILEWIDTH if vertical else TILEWIDTH * 2,
                       TILEHEIGHT * 2 if vertical else TILEHEIGHT)
        pair.fill(Qt.black)
        reference = RESOURCES.tilesets.get(self.reference.tileset_nid)
        candidate = RESOURCES.tilesets.get(match.tile.tileset_nid)
        if (reference is None or candidate is None or self.reference.position not in reference.subpixmaps
                or match.tile.position not in candidate.subpixmaps):
            return pair
        first = reference.subpixmaps[self.reference.position]
        second = candidate.subpixmaps[match.tile.position]
        if self.direction in ('N', 'W'):
            first, second = second, first
        painter = QPainter(pair)
        painter.drawPixmap(0, 0, first)
        painter.drawPixmap(0 if vertical else TILEWIDTH, TILEHEIGHT if vertical else 0, second)
        painter.end()
        return pair.scaled(pair.width() * scale, pair.height() * scale, Qt.KeepAspectRatio, Qt.FastTransformation)

    def selected(self):
        row = self.results.currentRow()
        return self.matches[row] if 0 <= row < len(self.matches) else None

    def show_preview(self, *args):
        match = self.selected()
        if match:
            pixmap = self.pair_pixmap(match, 5)
            painter = QPainter(pixmap)
            painter.setPen(QPen(QColor('#ffd45c'), 1, Qt.DashLine))
            if self.direction in ('N', 'S'):
                painter.drawLine(0, TILEHEIGHT * 5, pixmap.width(), TILEHEIGHT * 5)
            else:
                painter.drawLine(TILEWIDTH * 5, 0, TILEWIDTH * 5, pixmap.height())
            painter.end()
            self.preview.setPixmap(pixmap)
        self.update_actions()

    def update_actions(self):
        match = self.selected()
        self.brush_button.setEnabled(match is not None)
        target = self.target_pos()
        self.place_button.setEnabled(match is not None and target is not None and
                                     self.editor.current.check_bounds(target) and
                                     self.editor.view.get_current_layer().visible)

    def use_as_brush(self, *args):
        match = self.selected()
        if not match:
            return
        menu = self.editor.tileset_menu
        if match.tile.tileset_nid not in self.editor.current.tilesets:
            self.refresh()
            return
        menu.tab_bar.setCurrentIndex(self.editor.current.tilesets.index(match.tile.tileset_nid))
        menu.view.current_coords = {match.tile.position}
        menu.view.update_view()
        self.editor.void_right_selection()
        self.editor.check_brush()
        self.editor.resource_tabs.setCurrentWidget(menu)
        self.editor.view.update_view()

    def place_candidate(self):
        match = self.selected()
        target = self.target_pos()
        layer = self.editor.view.get_current_layer()
        if not match or target is None or not self.editor.current.check_bounds(target) or not layer.visible:
            return
        sheet = RESOURCES.tilesets.get(match.tile.tileset_nid)
        if sheet is None or match.tile.tileset_nid not in self.editor.current.tilesets:
            self.refresh()
            return
        layer.set_sprite(target, match.tile.tileset_nid, match.tile.position)
        if match.tile.position in sheet.terrain_grid:
            layer.terrain_grid[target] = sheet.terrain_grid[match.tile.position]
        self.editor.commit_edit()
        self.editor.view.update_view()
