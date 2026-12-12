from enum import Enum
from render_text import TextRenderer
from helpers import draw_rect, draw_texture, get_offsets, resource_path, calculate_text_width
from view_constants import ViewConstants
from helpers import draw_table_shadow, draw_table_background, draw_table_header, draw_table_row, draw_table_borders
import time
import gl_wrapper as gl


class PreviewConstants(Enum):
    """Preview screen configuration constants."""

    # Layout positioning
    START_X_OFFSET = 100  # Offset from card left edge

    # Title
    TITLE_Y = 75
    TITLE_SIZE = 24
    TITLE_THICKNESS = 1
    TITLE_LETTER_SPACING = 1

    # Preview table (full screen view)
    LABEL_Y = 120
    TABLE_Y = 120
    TABLE_WIDTH = 500
    TABLE_ROW_HEIGHT = 30
    TABLE_HEADER_HEIGHT = 35
    TABLE_PADDING = 12
    TABLE_BORDER_WIDTH = 2

    # Table styling
    TABLE_BG = (1, 1, 1, 1)  # White background
    TABLE_BORDER = (0, 0, 0, 1)  # Black border
    TABLE_HEADER_BG = (1, 1, 1, 1)  # White header
    SHADOW_COLOR = (0.5, 0.5, 0.5, 0.5)  # Grey shadow
    SHADOW_LAYERS = 3
    COL1_WIDTH = 350  # Folder type column
    COL2_WIDTH = 150  # Count column

    # Back button (upper left corner where menu ends)
    BACK_BTN_X_OFFSET = 20  # Offset from left edge where menu ends
    BACK_BTN_Y_OFFSET = 20  # Offset from top
    BACK_BTN_WIDTH = 80  # Width of arrow button
    BACK_BTN_HEIGHT = 75  # Height of arrow button
    BACK_BTN_ICON = "Assets/arrow_right.png"  # Path to back arrow icon

    # Colors
    TEXT_PRIMARY = (128, 30, 40, 255)
    TEXT_LABEL = (200, 135, 85, 255)
    TEXT_BLACK = (0, 0, 0, 255)  # Black text for headers and totals
    BUTTON_BG = (235/255, 220/255, 200/255, 1)
    BUTTON_TEXT = (255, 255, 255, 255)
    BUTTON_SHADOW_COLOR = (200, 135, 85, 255)  # Warm shadow matching app color scheme

    # Sizing
    TEXT_SIZE = 12
    BUTTON_TEXT_SIZE = 14

    # Text content
    TITLE_TEXT = "Summary"
    HEADER_FOLDER_TYPE = "File Type"
    HEADER_FILES = "Number of Files"
    TOTAL_TEXT = "Total"
    BACK_BTN_DEST = "Organizer"

    # Text image assets
    TITLE_IMAGE = "Assets/summary_preview_text.png"

class Preview:
    """Preview screen showing files to be organized before confirming."""

    def __init__(self, data, background=None):
        """Initialize the preview screen.

        Parameters
        ----------
        background : Background
            The shared Background instance for text cutout effects.
        """
        self.results = None
        self.background = background
        self.text_renderer = TextRenderer()
        self.start_time = time.time()
        self.get_offsets = get_offsets

        self.back_btn_texture = gl.load_texture(resource_path(PreviewConstants.BACK_BTN_ICON.value), transpose=True)
        # Load title image
        self.title_image = gl.load_texture(resource_path(PreviewConstants.TITLE_IMAGE.value), transpose=True)

        # Data to display (set by organizer)
        self.preview_data = data

        # Back button state
        self.back_icon = None  # Loaded on first draw
        self.back_btn_x = 0
        self.back_btn_y = 0

        # Callbacks for button actions
        self.on_back = None  # Function to call when back button is clicked

    def draw_title(self):
        # Draw title as image
        title_x = ViewConstants.CARD_X.value + PreviewConstants.START_X_OFFSET.value
        title_y = ViewConstants.CARD_Y.value + PreviewConstants.TITLE_Y.value

        draw_texture(
            self.title_image[0],
            title_x,
            title_y,
            self.title_image[1].width,
            self.title_image[1].height
        )

    def calculate_table_dimensions(self):
        # Calculate table dimensions
        total_files = 0
        if self.preview_data is None:
            num_rows = 0
        else:
            num_rows = len(self.preview_data)

        table_height = (PreviewConstants.TABLE_HEADER_HEIGHT.value +
                       (num_rows * PreviewConstants.TABLE_ROW_HEIGHT.value) +
                       PreviewConstants.TABLE_ROW_HEIGHT.value)  # +1 for total row

        table_x = ViewConstants.CARD_X.value + PreviewConstants.START_X_OFFSET.value
        table_y = ViewConstants.CARD_Y.value + PreviewConstants.TABLE_Y.value
        table_width = PreviewConstants.TABLE_WIDTH.value
        return {"total_files": total_files, "num_rows": num_rows, "table_height": table_height, "table_x": table_x, "table_y": table_y, "table_width": table_width}

    def draw_back_btn(self):

        # Calculate back button position (upper left corner where menu ends)
        self.back_btn_x = ViewConstants.SIDEBAR_WIDTH.value + PreviewConstants.BACK_BTN_X_OFFSET.value
        self.back_btn_y = PreviewConstants.BACK_BTN_Y_OFFSET.value

        # Draw back button icon
        draw_texture(
            self.back_btn_texture[0],
            self.back_btn_x,
            self.back_btn_y,
            PreviewConstants.BACK_BTN_WIDTH.value,
            PreviewConstants.BACK_BTN_HEIGHT.value
        )

    def draw(self):
        """Draw the preview screen."""
        # Draw title with cutout effect
        
        self.draw_title()
        self.draw_back_btn()

        dimensions = self.calculate_table_dimensions()

        # Draw 3D shadow layers
        draw_table_shadow(
            dimensions["table_x"],
            dimensions["table_y"],
            dimensions["table_width"],
            dimensions["table_height"],
            PreviewConstants.SHADOW_LAYERS.value,
            PreviewConstants.SHADOW_COLOR.value
        )

        # Draw main table background
        draw_table_background(
            dimensions["table_x"],
            dimensions["table_y"],
            dimensions["table_width"],
            dimensions["table_height"],
            PreviewConstants.TABLE_BG.value
        )

        # Draw header row
        padding = PreviewConstants.TABLE_PADDING.value
        draw_table_header(
            self.text_renderer,
            dimensions["table_x"],
            dimensions["table_y"],
            dimensions["table_width"],
            PreviewConstants.TABLE_HEADER_HEIGHT.value,
            padding,
            [PreviewConstants.HEADER_FOLDER_TYPE.value, PreviewConstants.HEADER_FILES.value],
            [0, PreviewConstants.COL1_WIDTH.value],
            PreviewConstants.TABLE_HEADER_BG.value,
            PreviewConstants.TEXT_SIZE.value,
            PreviewConstants.TEXT_BLACK.value
        )

        # Draw data rows
        current_y = dimensions["table_y"] + PreviewConstants.TABLE_HEADER_HEIGHT.value
        if self.preview_data:
            for folder_name, files in self.preview_data.items():
                count = len(files)
                dimensions["total_files"] += count

                draw_table_row(
                    self.text_renderer,
                    dimensions["table_x"],
                    current_y,
                    PreviewConstants.TABLE_ROW_HEIGHT.value,
                    padding,
                    [folder_name, f"{count}"],
                    [0, PreviewConstants.COL1_WIDTH.value],
                    PreviewConstants.TEXT_SIZE.value,
                    PreviewConstants.TEXT_PRIMARY.value
                )
                current_y += PreviewConstants.TABLE_ROW_HEIGHT.value

            # Draw total row
            draw_table_row(
                self.text_renderer,
                dimensions["table_x"],
                current_y,
                PreviewConstants.TABLE_ROW_HEIGHT.value,
                padding,
                [PreviewConstants.TOTAL_TEXT.value, f"{dimensions['total_files']} "],
                [0, PreviewConstants.COL1_WIDTH.value],
                PreviewConstants.TEXT_SIZE.value,
                PreviewConstants.TEXT_BLACK.value,
                bg_color=PreviewConstants.TABLE_HEADER_BG.value
            )

            # Draw table borders
            draw_table_borders(
                dimensions["table_x"],
                dimensions["table_y"],
                dimensions["table_width"],
                dimensions["table_height"],
                PreviewConstants.TABLE_BORDER_WIDTH.value,
                PreviewConstants.TABLE_BORDER.value,
                header_height=PreviewConstants.TABLE_HEADER_HEIGHT.value,
                column_widths=[0, PreviewConstants.COL1_WIDTH.value],
                row_positions=[current_y]
            )

        

    def handle_click(self, x: float, y: float) -> bool:
        """Handle mouse clicks on back button.

        Parameters
        ----------
        x : float
            X position of click.
        y : float
            Y position of click.

        Returns
        -------
        bool
            True if click was handled.
        """
        # Back button
        if (self.back_btn_x <= x <= self.back_btn_x + PreviewConstants.BACK_BTN_WIDTH.value and
            self.back_btn_y <= y <= self.back_btn_y + PreviewConstants.BACK_BTN_HEIGHT.value):
            if self.on_back:
                self.on_back()
            return PreviewConstants.BACK_BTN_DEST.value

        return None

    def handle_mouse_move(self, x: float, y: float):
        """Handle mouse movement (not used)."""
        pass

    def handle_scroll(self, yoffset: float):
        """Handle scroll (not used)."""
        pass

    def handle_key(self, key, scancode, action, mods, window=None):
        """Handle keyboard input (not used)."""
        pass

    def get_data(self):
        """Get the preview data."""
        return None

    def set_data(self, data):
        """Set the preview data.
        Parameters
        ----------
        data : dict
            Dictionary mapping folder names to lists of files.
        """
        self.preview_data = data
