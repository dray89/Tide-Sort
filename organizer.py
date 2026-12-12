from enum import Enum
from typing import Optional, Dict, List
from render_text import TextRenderer
from helpers import draw_rect, draw_texture, draw_button_cutout, resource_path, calculate_text_width
from view_constants import ViewConstants
from preview import Preview
import clean_dir
import gl_wrapper as gl
import tkinter as tk
from tkinter import filedialog
from history import HistoryDatabase
from helpers import get_offsets

class OrganizerConstants(Enum):
    """Folder organizer screen configuration constants."""

    # Colors (RGBA 0-255 for text, 0-1 for backgrounds)
    TEXT_LABEL = (200, 135, 85, 255)
    TEXT_PRIMARY = (128, 30, 40, 255) 
    TEXT_SUCCESS = (34, 139, 34, 255)
    TEXT_ERROR = (220, 53, 69, 255)
    TEXT_PLACEHOLDER = (150, 150, 150, 255)

    # Button colors
    BUTTON_BG = (235/255, 220/255, 200/255, 1)
    BUTTON_BG_HOVER = (235/255, 220/255, 200/255, 1)
    BUTTON_TEXT = (255, 255, 255, 255) # (200, 135, 85, 255)
    BUTTON_TEXT_ON_TEXTURE = (255, 255, 255, 255)

    # Input field colors
    INPUT_BG = (1, 1, 1, 1)
    INPUT_BORDER = (0.7, 0.7, 0.7, 1)
    INPUT_TEXT = (30, 30, 30, 255)
    INPUT_BORDER_THICKNESS = 2

    # Layout positioning (relative to card)
    START_X = ViewConstants.CARD_X.value + 40
    START_Y = ViewConstants.CARD_Y.value + 20

    # Before/After visual demonstration
    DEMO_VISUAL_Y = 60  # Position for visual demo
    DEMO_IMAGE_WIDTH = 250  # Width of before_after image
    DEMO_IMAGE_HEIGHT = 200  # Height of before_after image
    # Calculate centered position for the visual
    DEMO_START_X = ViewConstants.CARD_X.value + (ViewConstants.CARD_WIDTH.value // 2) - (DEMO_IMAGE_WIDTH // 2)

    # Path input section
    PATH_LABEL_Y = 320
    PATH_LABEL_THICKNESS = 1
    PATH_INPUT_Y = 355
    PATH_INPUT_WIDTH = 500
    PATH_INPUT_HEIGHT = 35
    PATH_INPUT_PADDING = 10
    PATH_INPUT_THICKNESS = 1
    PATH_MAX_DISPLAY_LENGTH = 60
    PATH_TRUNCATE_LENGTH = 57

    # Browse button
    BROWSE_BTN_TEXT = "Browse"
    BROWSE_BTN_X = START_X + PATH_INPUT_WIDTH + 20
    BROWSE_BTN_Y = PATH_INPUT_Y
    BROWSE_BTN_WIDTH = 100
    BROWSE_BTN_HEIGHT = 35
    BROWSE_BTN_TEXT_OFFSET_X = 25
    BROWSE_BTN_TEXT_OFFSET_Y = 10
    BROWSE_BTN_TEXT_THICKNESS = 3  # Increased for more pronounced effect
    BROWSE_BTN_SHADOW_COLOR = (80,80,80,255)  # White shadow for depth

    # Organize button
    ORGANIZE_BTN_X = START_X
    ORGANIZE_BTN_Y = PATH_INPUT_Y + PATH_INPUT_HEIGHT
    ORGANIZE_BTN_WIDTH = 100
    ORGANIZE_BTN_HEIGHT = 100
    ORGANIZE_BTN_TEXT_THICKNESS = 3  # Increased for 3D depth effect

    # Preview section (table style - full screen view)
    PREVIEW_TITLE_Y = 60
    PREVIEW_TITLE_SIZE = 24
    PREVIEW_LABEL_Y = 120
    PREVIEW_LABEL_THICKNESS = 1
    PREVIEW_TABLE_Y = 160
    PREVIEW_TABLE_WIDTH = 600
    PREVIEW_TABLE_ROW_HEIGHT = 30
    PREVIEW_TABLE_HEADER_HEIGHT = 35
    PREVIEW_TABLE_PADDING = 12
    PREVIEW_OVERFLOW_PADDING = 40

    # Preview view buttons
    PREVIEW_CONFIRM_BTN_Y = 600
    PREVIEW_CONFIRM_BTN_WIDTH = 200
    PREVIEW_CONFIRM_BTN_HEIGHT = 45

    # Sizing
    LABEL_SIZE = 14
    TEXT_SIZE = 12
    BUTTON_TEXT_SIZE = 14

    # Text content
    START_BUTTON = 'Assets/button_start.png'
    BEFORE_AFTER_BTN = 'Assets/before_after.png'

    START_BTN_SHADOW = (80, 80, 80, 255)
    FILE_DIALOGUE_TEXT = "Select Folder to Organize"
    START_BUTTON_DEST = 'Summary'

    # Text image assets
    TITLE_IMAGE = "Assets/app_name.png"
    PATH_LABEL_IMAGE = "Assets/path_label_text_organizer.png"
    PLACEHOLDER_IMAGE = "Assets/placeholder_text_organizer.png"
    TITLE_Y_OFFSET = 0
    TITLE_Y = ViewConstants.CARD_Y.value 
    SCALE_SELECTION_LABEL = 1.3  # Scale down selection label image for better fit
    SCALE_PLACEHOLDER = 1.4  # Scale down placeholder image for better fit

class FolderOrganizer:
    """Professional folder organization interface.

    Allows users to select a directory, preview what will be organized,
    and execute the organization with visual feedback.
    """

    def __init__(self, data = None, background=None):
        """Set up the organizer screen.

        Parameters
        ----------
        background : Background
            The shared Background instance for text cutout effects.
        """
        # Remember the selected folder path
        self.data = data
        self.selected_path = ""

        # Store results after organizing
        self.preview_data: Dict[str, any] = {}
        self.results = None
        self.error_message = None

        # History database for logging
        self.history_db = HistoryDatabase()

        # Track button hover states
        self.browse_btn_hover = False
        self.organize_btn_hover = False

        # Store background reference for text cutouts
        self.background = background

        # Create word-drawing helper
        self.text_renderer = TextRenderer()
        self.font = None
        # Load before/after demo image
        self.before_after_image = gl.load_texture(resource_path(OrganizerConstants.BEFORE_AFTER_BTN.value), transpose=True)

        # Load button textures
        self.button_start_texture = gl.load_texture(resource_path(OrganizerConstants.START_BUTTON.value), transpose=True)

        # Load text image assets
        self.title_image = gl.load_texture(resource_path(OrganizerConstants.TITLE_IMAGE.value), transpose=True)
        self.path_label_image = gl.load_texture(resource_path(OrganizerConstants.PATH_LABEL_IMAGE.value), transpose=True)
        self.placeholder_image = gl.load_texture(resource_path(OrganizerConstants.PLACEHOLDER_IMAGE.value), transpose=True)

    def draw_before_after_image(self, demo_x, demo_y):
        # Draw before/after image
        draw_texture(
            self.before_after_image[0],
            demo_x,
            demo_y,
            OrganizerConstants.DEMO_IMAGE_WIDTH.value,
            OrganizerConstants.DEMO_IMAGE_HEIGHT.value
        )

    def draw_title_cutout(self):
        # Draw title as image
        title_width = self.title_image[1].width
        title_x = ViewConstants.CARD_X.value + (ViewConstants.CARD_WIDTH.value // 2) - (title_width // 2)
        title_y = OrganizerConstants.TITLE_Y.value + OrganizerConstants.TITLE_Y_OFFSET.value

        draw_texture(
            self.title_image[0],
            title_x,
            title_y,
            title_width,
            self.title_image[1].height
        )

    def draw_selection_label(self):
        # Draw path selection label as image
        draw_texture(
            self.path_label_image[0],
            OrganizerConstants.START_X.value,
            OrganizerConstants.PATH_LABEL_Y.value,
            self.path_label_image[1].width/OrganizerConstants.SCALE_SELECTION_LABEL.value,
            self.path_label_image[1].height/OrganizerConstants.SCALE_SELECTION_LABEL.value
        )

    def draw_path_input_box(self):
        # Draw path input box
        draw_rect(
            OrganizerConstants.START_X.value,
            OrganizerConstants.PATH_INPUT_Y.value,
            OrganizerConstants.PATH_INPUT_WIDTH.value,
            OrganizerConstants.PATH_INPUT_HEIGHT.value,
            OrganizerConstants.INPUT_BG.value
        )

        # Draw path input border
        draw_rect(
            OrganizerConstants.START_X.value,
            OrganizerConstants.PATH_INPUT_Y.value,
            OrganizerConstants.PATH_INPUT_WIDTH.value,
            OrganizerConstants.INPUT_BORDER_THICKNESS.value,
            OrganizerConstants.INPUT_BORDER.value
        )
        draw_rect(
            OrganizerConstants.START_X.value,
            OrganizerConstants.PATH_INPUT_Y.value + OrganizerConstants.PATH_INPUT_HEIGHT.value - OrganizerConstants.INPUT_BORDER_THICKNESS.value,
            OrganizerConstants.PATH_INPUT_WIDTH.value,
            OrganizerConstants.INPUT_BORDER_THICKNESS.value,
            OrganizerConstants.INPUT_BORDER.value
        )

    def draw_placeholder_text(self):
        """Draw placeholder text as image centered in search bar."""
        width = self.placeholder_image[1].width/OrganizerConstants.SCALE_PLACEHOLDER.value
        height = self.placeholder_image[1].height/OrganizerConstants.SCALE_PLACEHOLDER.value
        placeholder_x = OrganizerConstants.START_X.value + (OrganizerConstants.PATH_INPUT_WIDTH.value // 2) - (width // 2)
        placeholder_y = OrganizerConstants.PATH_INPUT_Y.value + (OrganizerConstants.PATH_INPUT_HEIGHT.value // 2) - (height // 2)

        draw_texture(
            self.placeholder_image[0],
            placeholder_x,
            placeholder_y,
            width,
            height
            
        )

    def draw_path_text(self):

        # Draw selected path text (if any)
        if self.selected_path:
            # Truncate long paths
            display_path = self.selected_path
            if len(display_path) > OrganizerConstants.PATH_MAX_DISPLAY_LENGTH.value:
                display_path = "..." + display_path[-OrganizerConstants.PATH_TRUNCATE_LENGTH.value:]

            self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, OrganizerConstants.TEXT_SIZE.value)
            self.text_renderer.draw_text_over_image(
                text = display_path,
                x_px = OrganizerConstants.START_X.value + OrganizerConstants.PATH_INPUT_PADDING.value,
                y_px = OrganizerConstants.PATH_INPUT_Y.value + OrganizerConstants.PATH_INPUT_PADDING.value,
                screen_w = ViewConstants.WINDOW_WIDTH.value,
                screen_h = ViewConstants.WINDOW_HEIGHT.value,
                color = OrganizerConstants.INPUT_TEXT.value
            )
        else:
            self.draw_placeholder_text()


    def draw_browse_btn(self):
        # Draw browse button using centralized helper function
        font = self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, OrganizerConstants.BUTTON_TEXT_SIZE.value)
        w = calculate_text_width(OrganizerConstants.BROWSE_BTN_TEXT.value, OrganizerConstants.BUTTON_TEXT_SIZE.value, font)
        draw_button_cutout(
            self.text_renderer,
            self.background.texture_id,
            OrganizerConstants.BROWSE_BTN_X.value,
            OrganizerConstants.BROWSE_BTN_Y.value,
            OrganizerConstants.BROWSE_BTN_WIDTH.value,
            OrganizerConstants.BROWSE_BTN_HEIGHT.value,
            OrganizerConstants.BROWSE_BTN_TEXT.value,
            w,
            font,
            OrganizerConstants.BROWSE_BTN_TEXT_OFFSET_X.value,
            OrganizerConstants.BROWSE_BTN_TEXT_OFFSET_Y.value,
            OrganizerConstants.BUTTON_TEXT_SIZE.value,
            OrganizerConstants.BROWSE_BTN_TEXT_THICKNESS.value,
            OrganizerConstants.BUTTON_TEXT_ON_TEXTURE.value,
            OrganizerConstants.BROWSE_BTN_SHADOW_COLOR.value
        )

    def draw_start_btn(self):
        # Draw button texture
        draw_texture(
            self.button_start_texture[0],
            OrganizerConstants.ORGANIZE_BTN_X.value,
            OrganizerConstants.ORGANIZE_BTN_Y.value,
            OrganizerConstants.ORGANIZE_BTN_WIDTH.value,
            OrganizerConstants.ORGANIZE_BTN_HEIGHT.value
        )

        
    def draw(self):
        """Show the organizer interface on screen."""
        # White card is drawn by background.py, just draw content

        # Draw before/after visual demonstration
        demo_x = OrganizerConstants.DEMO_START_X.value
        demo_y = ViewConstants.CARD_Y.value + OrganizerConstants.DEMO_VISUAL_Y.value

        self.draw_before_after_image(demo_x, demo_y)

        self.draw_title_cutout()

        self.draw_selection_label()

        self.draw_path_input_box()

        self.draw_path_text()
        
        self.draw_browse_btn()

        self.draw_start_btn()


    def handle_click(self, x: float, y: float) -> bool:
        """Check if user clicked on a button.

        Args:
            x: Where they clicked left-to-right
            y: Where they clicked top-to-bottom

        Returns:
            True if we handled the click
        """

        # Check browse button click
        if (OrganizerConstants.BROWSE_BTN_X.value <= x <= OrganizerConstants.BROWSE_BTN_X.value + OrganizerConstants.BROWSE_BTN_WIDTH.value and
            OrganizerConstants.BROWSE_BTN_Y.value <= y <= OrganizerConstants.BROWSE_BTN_Y.value + OrganizerConstants.BROWSE_BTN_HEIGHT.value):
            self._browse_folder()
            return 

        # Check organize button click
        if (OrganizerConstants.ORGANIZE_BTN_X.value <= x <= OrganizerConstants.ORGANIZE_BTN_X.value + OrganizerConstants.ORGANIZE_BTN_WIDTH.value and
            OrganizerConstants.ORGANIZE_BTN_Y.value <= y <= OrganizerConstants.ORGANIZE_BTN_Y.value + OrganizerConstants.ORGANIZE_BTN_HEIGHT.value):
            if self.selected_path:
                self._organize_folder()
                switch_view = OrganizerConstants.START_BUTTON_DEST.value
                return switch_view

        return 

    def handle_mouse_move(self, x: float, y: float):
        """Track mouse position for button hover effects.

        Args:
            x: Mouse position left-to-right
            y: Mouse position top-to-bottom
        """
        # Check browse button hover
        self.browse_btn_hover = (
            OrganizerConstants.BROWSE_BTN_X.value <= x <= OrganizerConstants.BROWSE_BTN_X.value + OrganizerConstants.BROWSE_BTN_WIDTH.value and
            OrganizerConstants.BROWSE_BTN_Y.value <= y <= OrganizerConstants.BROWSE_BTN_Y.value + OrganizerConstants.BROWSE_BTN_HEIGHT.value
        )

        # Check organize button hover (only if path selected)
        if self.selected_path:
            self.organize_btn_hover = (
                OrganizerConstants.ORGANIZE_BTN_X.value <= x <= OrganizerConstants.ORGANIZE_BTN_X.value + OrganizerConstants.ORGANIZE_BTN_WIDTH.value and
                OrganizerConstants.ORGANIZE_BTN_Y.value <= y <= OrganizerConstants.ORGANIZE_BTN_Y.value + OrganizerConstants.ORGANIZE_BTN_HEIGHT.value
            )
        else:
            self.organize_btn_hover = False

    def handle_scroll(self, yoffset: float):
        """Handle mouse scroll (not used in this view).

        Args:
            yoffset: How much they scrolled
        """
        pass

    def handle_key(self, key, scancode, action, mods, window=None):
        """Handle keyboard input (not used in this view).

        Args:
            key: Which key they pressed
            scancode: Computer's number for that key
            action: Did they press down or let go
            mods: Were they holding Shift, Ctrl, etc.
        """
        pass

    def _browse_folder(self):
        """Open folder browser dialog."""

        root = tk.Tk()
        root.withdraw()  # Hide main window
        root.attributes('-topmost', True)  # Bring dialog to front
        root.focus_force()  # Ensure it gets focus

        root.update()  # Forces the window state updates to happen immediately

        folder_path = filedialog.askdirectory(
            title= OrganizerConstants.FILE_DIALOGUE_TEXT.value,
            parent=root
        )

        root.destroy()  # Clean up tkinter properly

        if folder_path:
            # Validate the path
            valid, abs_path, error = clean_dir.check_path(folder_path)

            if valid:
                self.selected_path = abs_path
                self.preview_data = clean_dir.preview_organization(abs_path)
                self.results = None
                self.error_message = None
                self.show_preview = False
            else:
                self.selected_path = ""
                self.preview_data = {}
                self.error_message = error
                self.results = {'errors': [error]}
                self.show_preview = False

    def _organize_folder(self):
        """Execute the folder organization."""
        # Organize the directory
        success, results = clean_dir.organize_directory(self.selected_path)

        self.results = results

        if not success or results.get('errors'):
            # Build error message
            errors = results.get('errors', [])
            if errors:
                self.error_message = errors[0]  # Show first error
        else:
            self.error_message = None

        # Save to history with individual file moves
        self.history_db.add_history_entry(
            folder_path=self.selected_path,
            file_moves=results.get('file_moves', []),
            errors=results.get('errors', []),
            success=success
        )
        

    def _reset(self):
        """Reset the interface for another organization."""
        self.selected_path = ""
        self.preview_data = {}
        self.results = None
        self.error_message = None
        self.show_preview = False

    def get_data(self) -> Dict[str, any]:
        """Get the results data after organization.
        Returns:
            Results dictionary with stats and errors
        """
        return self.preview_data if self.preview_data else {}
