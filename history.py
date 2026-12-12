from enum import Enum
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime
import sqlite3
import os
import platform
import glfw_wrapper as glfw
from render_text import TextRenderer
from helpers import draw_card_with_shadow, draw_rect, draw_button_cutout, resource_path
from helpers import get_offsets
from view_constants import ViewConstants, AppConstants
import time
from helpers import draw_table_shadow, draw_table_background, draw_table_header, draw_table_row, draw_table_borders, draw_texture, calculate_text_width, calculate_column_widths
from PIL import ImageFont
import gl_wrapper as gl
from async_logger import AsyncLogger
import logging
from gui import AppWindowConstants
from OpenGL.GL import glBindVertexArray, glBindBuffer, GL_ARRAY_BUFFER

def get_app_data_dir() -> Path:
    """Get platform-appropriate application data directory.

    Returns:
        Path: Application data directory path
        - Windows: %LOCALAPPDATA%\\folder_organizer
        - macOS: ~/Library/Application Support/folder_organizer
        - Linux: ~/.local/share/folder_organizer
    """
    system = platform.system().lower()
    app_name = "Tide Sort"
     
    if system == "windows":
        # Use LOCALAPPDATA (better than APPDATA for logs/cache)
        base = Path(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")))
        return base / app_name

    elif system == "linux":
        # Use XDG_DATA_HOME if set, otherwise ~/.local/share
        xdg_data = os.environ.get("XDG_DATA_HOME")
        if xdg_data:
            return Path(xdg_data) / app_name
        return Path.home() / ".local" / "share" / app_name

    elif system == "darwin":  # macOS
        # ~/Library/Application Support
        return Path.home() / "Library" / "Application Support" / app_name

    else:
        # Fallback to home directory
        return Path.home() / f".{app_name}"


class HistoryDatabase:
    """SQLite database manager for folder organization history."""

    def __init__(self, db_path: Optional[Path] = None):
        """Initialize the history database.

        Args:
            db_path: Optional custom database path. If None, uses AppData directory.
        """
        self.MAX = 10000
        if db_path is None:
            app_dir = get_app_data_dir()
            app_dir.mkdir(parents=True, exist_ok=True)
            db_path = app_dir / "history.db"

        self.db_path = db_path
        self.conn = self._init_database()
        

    def _init_database(self) -> sqlite3.Connection:
        """Initialize the SQLite database with required tables.

        Returns:
            sqlite3.Connection: Open database connection.
        """
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))

        # Enable foreign keys
        conn.execute("PRAGMA foreign_keys = ON")

        # Check if we need to migrate old schema
        try:
            cursor = conn.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name='organization_errors'
            """)
            errors_table_exists = cursor.fetchone() is not None
        except sqlite3.OperationalError:
            errors_table_exists = False

        # Create sessions table to group related file moves
        conn.execute("""
            CREATE TABLE IF NOT EXISTS organization_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                folder_path TEXT NOT NULL,
                organized_at TEXT NOT NULL,
                success INTEGER NOT NULL
            )
        """)

        # Create file moves table for individual file records
        conn.execute("""
            CREATE TABLE IF NOT EXISTS file_moves (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                origin_path TEXT NOT NULL,
                dest_path TEXT NOT NULL,
                extension TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES organization_sessions(id) ON DELETE CASCADE
            )
        """)

        # Create errors table for error tracking
        conn.execute("""
            CREATE TABLE IF NOT EXISTS organization_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                error_message TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES organization_sessions(id) ON DELETE CASCADE
            )
        """)

        conn.commit()
        return conn

    def add_history_entry(self, folder_path: str, file_moves: List[Dict[str, str]],
                         errors: Optional[List[str]] = None, success: bool = True) -> int:
        """Add a new organization session with individual file moves.

        Args:
            folder_path: Path to the folder that was organized.
            file_moves: List of dicts with keys: filename, origin_path, dest_path, extension
            errors: Optional list of error messages.
            success: Whether the organization was successful.

        Returns:
            int: ID of the created session.
        """
        timestamp = datetime.now()
        date_str = timestamp.strftime("%Y-%m-%d")
        time_str = timestamp.strftime("%H:%M:%S")
        timestamp_iso = timestamp.isoformat()

        # Create session
        cursor = self.conn.execute("""
            INSERT INTO organization_sessions
            (folder_path, organized_at, success)
            VALUES (?, ?, ?)
        """, (folder_path, timestamp_iso, int(success)))

        session_id = cursor.lastrowid

        # Add individual file moves
        for move in file_moves:
            self.conn.execute("""
                INSERT INTO file_moves
                (session_id, filename, origin_path, dest_path, extension, date, time)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (session_id, move['filename'], move['origin_path'],
                  move['dest_path'], move['extension'], date_str, time_str))

        # Add error details if any
        if errors:
            for error in errors:
                self.conn.execute("""
                    INSERT INTO organization_errors (session_id, error_message)
                    VALUES (?, ?)
                """, (session_id, error))

        self.conn.commit()
        self.purge_excess_records()

        return session_id

    def get_all_sessions(self, limit: int = 100) -> List[Dict]:
        """Get all organization sessions with summary stats.

        Args:
            limit: Maximum number of sessions to return.

        Returns:
            List[Dict]: List of session summaries.
        """
        cursor = self.conn.execute("""
            SELECT s.id, s.folder_path, s.organized_at, s.success,
                   COUNT(DISTINCT f.id) as files_moved,
                   COUNT(DISTINCT e.id) as errors_count
            FROM organization_sessions s
            LEFT JOIN file_moves f ON s.id = f.session_id
            LEFT JOIN organization_errors e ON s.id = e.session_id
            GROUP BY s.id
            ORDER BY s.organized_at DESC
            LIMIT ?
        """, (limit,))

        entries = []
        for row in cursor.fetchall():
            entries.append({
                'id': row[0],
                'folder_path': row[1],
                'organized_at': row[2],
                'success': bool(row[3]),
                'files_moved': row[4],
                'errors_count': row[5]
            })

        return entries

    def get_file_moves(self, session_id: Optional[int] = None, limit: int = 1000) -> List[Dict]:
        """Get individual file move records.

        Args:
            session_id: Optional session ID to filter by. If None, returns all.
            limit: Maximum number of records to return.

        Returns:
            List[Dict]: List of file move records.
        """
        if session_id:
            cursor = self.conn.execute("""
                SELECT id, session_id, filename, origin_path, dest_path, extension, date, time
                FROM file_moves
                WHERE session_id = ?
                ORDER BY date DESC, time DESC
                LIMIT ?
            """, (session_id, limit))
        else:
            cursor = self.conn.execute("""
                SELECT id, session_id, filename, origin_path, dest_path, extension, date, time
                FROM file_moves
                ORDER BY date DESC, time DESC
                LIMIT ?
            """, (limit,))

        moves = []
        for row in cursor.fetchall():
            moves.append({
                'id': row[0],
                'session_id': row[1],
                'filename': row[2],
                'origin_path': row[3],
                'dest_path': row[4],
                'extension': row[5],
                'date': row[6],
                'time': row[7]
            })

        return moves

    def get_errors_for_session(self, session_id: int) -> List[str]:
        """Get all errors for a specific session.

        Args:
            session_id: ID of the session.

        Returns:
            List[str]: List of error messages.
        """
        cursor = self.conn.execute("""
            SELECT error_message
            FROM organization_errors
            WHERE session_id = ?
        """, (session_id,))

        return [row[0] for row in cursor.fetchall()]

    def delete_session(self, session_id: int) -> bool:
        """Delete a session and its associated file moves and errors.

        Args:
            session_id: ID of the session to delete.

        Returns:
            bool: True if session was deleted, False otherwise.
        """
        cursor = self.conn.execute("""
            DELETE FROM organization_sessions WHERE id = ?
        """, (session_id,))
        self.conn.commit()
        return cursor.rowcount > 0

    def clear_all_history(self):
        """Clear all history entries."""
        self.conn.execute("DELETE FROM organization_sessions")
        self.conn.execute("DELETE FROM file_moves")
        self.conn.execute("DELETE FROM organization_errors")
        self.conn.commit()

    def get_lifetime_stats(self) -> Dict[str, int]:
        """Get lifetime statistics for all organized files.

        Returns:
            Dict[str, int]: Dictionary mapping extension to count of files organized.
        """
        cursor = self.conn.execute("""
            SELECT extension, COUNT(*) as count
            FROM file_moves
            GROUP BY extension
            ORDER BY count DESC, extension ASC
        """)

        stats = {}
        for row in cursor.fetchall():
            extension = row[0]
            count = row[1]
            stats[extension] = count

        return stats

    def get_total_files_organized(self) -> int:
        """Get total count of all files organized.

        Returns:
            int: Total number of files organized across all sessions.
        """
        cursor = self.conn.execute("SELECT COUNT(*) FROM file_moves")
        result = cursor.fetchone()
        return result[0] if result else 0

    def close(self):
        """Close the database connection."""
        if self.conn:
            self.conn.close()

    def purge_excess_records(self):
        """
        Purges oldest rows from a SQLite table so total rows never exceed max_rows.

        Args:
            db_path (str): Path to the SQLite database file.
            table (str): Table name to purge.
            id_column (str): Column used to determine "oldest" records (INTEGER PRIMARY KEY or timestamp).
            max_rows (int): Maximum allowed rows in the table.
        """
        max_rows = self.MAX
        cur = self.conn.cursor()

        # Count rows
        cur.execute(f"SELECT COUNT(*) FROM file_moves")
        total = cur.fetchone()[0]

        if total <= max_rows:
            self.conn.close()
            return 0  # nothing purged

        # How many rows to purge
        to_delete = total - max_rows

        # Purge the oldest rows
        cur.execute(f"""
            DELETE FROM file_moves
            WHERE id IN (
                SELECT id
                FROM file_moves
                ORDER BY id ASC
                LIMIT ?
            )
        """, (to_delete,))

        self.conn.commit()
        self.conn.close()

        return to_delete


class HistoryConstants(Enum):
    """History screen configuration constants."""
    # Text colors
    TEXT_COLOR = (45, 55, 72, 255)  # Dark slate for text
    TEXT_TITLE = (105, 24, 0, 255)  # Burgundy for title
    TEXT_SUCCESS = (34, 139, 34, 255)  # Green for successful operations
    TEXT_ERROR = (220, 53, 69, 255)  # Red for errors
    TEXT_MUTED = (150, 150, 150, 255)  # Gray for timestamps
    TEXT_BLACK = (0, 0, 0, 255)  # Black text for headers
    TEXT_PRIMARY = (128, 30, 40, 255)  # Primary color for focused elements
    SELECTED_ROW_BG = (0.9, 0.95, 1.0, 0.8)  # Light blue background for selected rows
    TEXT_LETTER_SPACING = 1
    # Layout
    TITLE = "History"
    START_X = ViewConstants.CARD_X.value + 40
    START_Y = ViewConstants.CARD_Y.value + 20
    TITLE_SIZE = 24
    TEXT_SIZE = 12
    TITLE_X_OFFSET = ViewConstants.CARD_WIDTH.value / 2 #Centered
    TEXT_WIDTH = calculate_text_width(TITLE, TITLE_SIZE, ViewConstants.FONT_TYPE.value)

    # Load More button
    LOAD_MORE_BTN_WIDTH = 100
    LOAD_MORE_BTN_HEIGHT = 40
    LOAD_MORE_INCREMENT = 10  # Load 10 more rows at a time
    LOAD_BTN_OFFSET = 15  # Vertical spacing between detail table and load more button
    LOAD_MORE_BTN_TEXT_Y_PADDING = 10  # Vertical padding for button text from top of button
    LOAD_MORE_BTN_TEXT_WIDTH_ESTIMATE = 80  # Approximate width of "Load More" text for horizontal centering
    LOAD_MORE_BTN_BORDER_THICKNESS = 3  # Border thickness for load more button
    LOAD_MORE_BTN_BORDER_COLOR = (0, 0, 0, 1)  # Black border color

    # Table styling (matching Preview table style)
    TABLE_BG = (1, 1, 1, 1)  # White background
    TABLE_BORDER = (0, 0, 0, 1)  # Black border
    TABLE_HEADER_BG = (1, 1, 1, 1)  # White header
    TABLE_HEADER_HEIGHT = 35
    TABLE_ROW_HEIGHT = 30
    TABLE_PADDING = 12  # Padding inside table cells (left/right margins for cell text)
    TABLE_BORDER_WIDTH = 2
    SHADOW_COLOR = (0.5, 0.5, 0.5, 0.5)  # Grey shadow
    SHADOW_LAYERS = 3
    MAX_CELL_CHARS = 40  # Maximum characters to display in any table cell
    TRUNCATION_SYMBOL = "..."  # Symbol to indicate truncated text

    # Table positioning
    LIFETIME_TABLE_X_OFFSET = TITLE_X_OFFSET/2 + ViewConstants.SIDEBAR_WIDTH.value
    # From card left edge (matches START_X offset)
    LIFETIME_TABLE_Y_OFFSET = 130  # Below search bar
    LIFETIME_TO_SUMMARY_SPACING = 30  # Vertical space between lifetime and summary tables
    SUMMARY_TABLE_Y_OFFSET = 130  # Below search bar (will be calculated dynamically after lifetime table)

    DETAIL_TABLE_X_OFFSET = TITLE_X_OFFSET/2 + ViewConstants.SIDEBAR_WIDTH.value
    DETAIL_TABLE_Y_SPACING = 30  # Vertical space between summary and detail tables
    DETAIL_TABLE_INITIAL_ROWS = 10  # Start with 10 rows
    COLUMN_PADDING = 5  # Horizontal spacing added to each column width (left + right padding per column)
    TITLE_TEXT = "History"
    # Table headers
    LIFETIME_HEADERS = ["Extension", "Files Organized"]
    SUMMARY_HEADERS = ["Date/Time", "Folder Path", "Files Moved"]
    DETAIL_HEADERS = ["Filename", "Extension", "Date", "Time"]
    SUBTITLE_TEXT = f"You have organized a total of {0} files."
    SUBTITLE_Y_OFFSET = START_Y + 40
    SUBTITLE_X_OFFSET = TITLE_X_OFFSET/2 + TEXT_WIDTH/2  # Centered
    SUBTITLE_SIZE = 14
    
    THICKNESS = 1
    SUBTITLE_LETTER_SPACING = 1
    TITLE_LETTER_SPACING = 1
    # Spacing constants
    SUBTITLE_SPACING = 10  # Vertical space between title and subtitle
    BULLET_LINE_SPACING = 5  # Vertical space between bulleted list items

    # Button constants (cutout buttons like browse button in organizer)
    BUTTON_WIDTH = 100
    BUTTON_HEIGHT = 35
    BUTTON_TEXT_SIZE = 14
    BUTTON_TEXT_THICKNESS = 3
    BUTTON_TEXT_ON_TEXTURE = (255, 255, 255, 255)  # White
    BUTTON_SHADOW_COLOR = (80, 80, 80, 255)  # Grey shadow
    BUTTON_SPACING = 20  # Horizontal spacing between buttons

    # Button positions (below subtitle)
    BUTTONS_Y = START_Y + TITLE_SIZE + SUBTITLE_SPACING + SUBTITLE_SIZE + 20

    # Button text
    LIFETIME_BTN_TEXT = "Lifetime"
    DETAIL_BTN_TEXT = "Detail"
    SUMMARY_BTN_TEXT = "Summary"

    # Button text offsets (for centering)
    LIFETIME_TEXT_OFFSET_X = 20
    DETAIL_TEXT_OFFSET_X = 28
    SUMMARY_TEXT_OFFSET_X = 18
    BUTTON_TEXT_OFFSET_Y = 10

    VERTICAL_SPACING = 15  # General vertical spacing between elements

    # Search bar
    # From card left edge (matches START_X offset)
    SEARCH_BAR_Y = 140  # Below title
    SEARCH_BAR_WIDTH = 400
    
    SEARCH_BAR_HEIGHT = 35
    SEARCH_BAR_BG = (1, 1, 1, 1)  # White background
    SEARCH_BAR_BORDER = (0.7, 0.7, 0.7, 1)  # Gray border
    SEARCH_BAR_BORDER_FOCUSED = (72, 95, 64, 255)  # Green from background
    SEARCH_BAR_BORDER_WIDTH = 2
    SEARCH_BAR_PADDING = 10
    SEARCH_PLACEHOLDER_TEXT = "Search by filename or date (YYYY-MM-DD)..."
    SEARCH_PLACEHOLDER_SUMMARY_TEXT = "Search by date, folder path, or folder..."
    SEARCH_PLACEHOLDER_COLOR = (150, 150, 150, 255)  # Gray
    SEARCH_TEXT_COLOR = (0, 0, 0, 255)  # Black

    # Text image assets
    TITLE_IMAGE = "Assets/history_title_text.png"
    SEARCH_PLACEHOLDER_DETAIL_IMAGE = "Assets/search_bar_placeholder_history_detail.png"
    SEARCH_PLACEHOLDER_SUMMARY_IMAGE = "Assets/search_bar_placeholder_history_summary.png"
    SCALE_PLACEHOLDER_IMAGE = 1.5

class History:
    """History screen with SQLite database."""

    def __init__(self, data = None, background=None):
        """Initialize the history screen with database.

        Parameters
        ----------
        background : Background
            The shared Background instance (for consistency with other views).
        """
        # Initialize logger
        self.logger = AsyncLogger(
            app_name="Tide Sort",
            log_level=logging.INFO,
            enable_console=False,
            enable_file=True,
            enable_json_format=False
        )

        self.data = data
        self.background = background
        self.text_renderer = TextRenderer()
        self.start_time = time.time()
        self.db = HistoryDatabase()
        self.history_entries = []
        self.load_history()
        self.padding = HistoryConstants.COLUMN_PADDING.value

        # Search and pagination state
        self.search_query = ""  # Current search text
        self.search_focused = False  # Whether search bar is focused
        self.detail_rows_to_show = HistoryConstants.DETAIL_TABLE_INITIAL_ROWS.value  # Number of detail rows to display
        self.filtered_file_moves = []  # Cached filtered results
        self.search_bar_x = 0  # Calculated during draw
        self.search_bar_y = 0  # Calculated during draw
        self.MAX_SUMMARY_ROWS = 5

        # View state: "lifetime", "detail", or "summary"
        self.current_view = "detail"  # Default to detail view
        self.load_more_btn_texture = gl.load_texture(resource_path('Assets/load_more.png'), transpose=True)
        self.current_y = HistoryConstants.START_Y.value

        # Load text images
        self.title_image = gl.load_texture(resource_path(HistoryConstants.TITLE_IMAGE.value), transpose=True)
        self.search_placeholder_detail_image = gl.load_texture(resource_path(HistoryConstants.SEARCH_PLACEHOLDER_DETAIL_IMAGE.value), transpose=True)
        self.search_placeholder_summary_image = gl.load_texture(resource_path(HistoryConstants.SEARCH_PLACEHOLDER_SUMMARY_IMAGE.value), transpose=True)

        # Row selection state
        self.selected_row_index = None  # Index of selected row in current table
        self.selected_row_data = None  # Data of selected row for copying
        self.table_row_positions = []  # List of (y, height, row_data) tuples for hit detection
        self.subtitle_color = self.sample_subtitle_color()

    def sample_subtitle_color(self):
        # Sample background color once at subtitle position for matching text color
        if self.background:
            subtitle_y = HistoryConstants.START_Y.value + HistoryConstants.TITLE_SIZE.value + HistoryConstants.SUBTITLE_SPACING.value
            subtitle_color = self.background.sample_color_at(
                int(HistoryConstants.START_X.value),
                int(subtitle_y)
            )
        else:
            subtitle_color = (128, 30, 40, 255)  # Default color

        return subtitle_color

    def load_history(self):
        """Load history from database."""
        try:
            self.history_entries = self.db.get_all_sessions(limit=50)
        except Exception as e:
            self.logger.error("Database history loading failed", exception=e)
            self.history_entries = []

    def add_entry(self, folder_path: str, file_moves: List[Dict[str, str]],
                  errors: Optional[List[str]] = None, success: bool = True):
        """Add a new history entry.

        Args:
            folder_path: Path to the folder that was organized.
            file_moves: List of dicts with keys: filename, origin_path, dest_path, extension
            errors: Optional list of error messages.
            success: Whether operation was successful.
        """
        try:
            self.db.add_history_entry(
                folder_path, file_moves, errors, success
            )
            self.load_history()  # Reload to update display
        except Exception as e:
            self.logger.error("Database entry addition failed", exception=e, folder_path=folder_path, files_count=len(file_moves))

    def search_file_moves(self, query: str) -> List[Dict]:
        """Search file moves with fuzzy matching on filename and date.

        Args:
            query: Search query (partial filename or date)

        Returns:
            List[Dict]: Filtered file move records
        """
        if not query:
            return self.db.get_file_moves(limit=1000)

        query_lower = query.lower().strip()
        all_moves = self.db.get_file_moves(limit=1000)

        # Fuzzy match: check if query substring exists in filename OR date
        matches = []
        for move in all_moves:
            filename_lower = move['filename'].lower()
            date_str = move['date']

            # Substring match on filename or date
            if query_lower in filename_lower or query_lower in date_str:
                matches.append(move)

        return matches

    def search_sessions(self, query: str) -> List[Dict]:
        """Search sessions with fuzzy matching on folder path, folder name, and date.

        Args:
            query: Search query (partial folder path, folder name, or date)

        Returns:
            List[Dict]: Filtered session records
        """
        if not query:
            return self.history_entries

        query_lower = query.lower().strip()

        # Fuzzy match: check if query substring exists in folder path, folder name, OR date
        matches = []
        for entry in self.history_entries:
            folder_path_lower = entry['folder_path'].lower()
            folder_name_lower = Path(entry['folder_path']).name.lower()
            timestamp = datetime.fromisoformat(entry['organized_at'])
            date_str = timestamp.strftime("%Y-%m-%d")

            # Substring match on folder path, folder name, or date
            if query_lower in folder_path_lower or query_lower in folder_name_lower or query_lower in date_str:
                matches.append(entry)

        return matches

    def draw_search_bar(self):
        """Draw search bar with text input."""
        self.search_bar_x = self.title_x + (self.title_width / 2) - (HistoryConstants.SEARCH_BAR_WIDTH.value) / 2
        SEARCH_BAR_X_OFFSET = 0
        self.search_bar_y = ViewConstants.CARD_Y.value + HistoryConstants.SEARCH_BAR_Y.value

        # Draw search bar background
        draw_rect(
            self.search_bar_x,
            self.search_bar_y,
            HistoryConstants.SEARCH_BAR_WIDTH.value,
            HistoryConstants.SEARCH_BAR_HEIGHT.value,
            HistoryConstants.SEARCH_BAR_BG.value
        )

        # Draw search bar border (green when focused, grey otherwise)
        border_color = HistoryConstants.SEARCH_BAR_BORDER_FOCUSED.value if self.search_focused else HistoryConstants.SEARCH_BAR_BORDER.value
        border_width = HistoryConstants.SEARCH_BAR_BORDER_WIDTH.value

        # Convert border color to 0-1 range if needed
        if isinstance(border_color, tuple) and len(border_color) == 4:
            if all(isinstance(c, int) for c in border_color):
                border_color = tuple(c/255 for c in border_color)

        # Top border
        draw_rect(self.search_bar_x, self.search_bar_y,
                  HistoryConstants.SEARCH_BAR_WIDTH.value, border_width,
                  border_color)
        # Bottom border
        draw_rect(self.search_bar_x,
                  self.search_bar_y + HistoryConstants.SEARCH_BAR_HEIGHT.value - border_width,
                  HistoryConstants.SEARCH_BAR_WIDTH.value, border_width,
                  border_color)
        # Left border
        draw_rect(self.search_bar_x, self.search_bar_y,
                  border_width, HistoryConstants.SEARCH_BAR_HEIGHT.value,
                  border_color)
        # Right border
        draw_rect(self.search_bar_x + HistoryConstants.SEARCH_BAR_WIDTH.value - border_width,
                  self.search_bar_y, border_width,
                  HistoryConstants.SEARCH_BAR_HEIGHT.value,
                  border_color)

        # Draw search text or placeholder
        if self.search_query:
            # Draw user's search query text
            self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.TEXT_SIZE.value)
            self.text_renderer.draw_text_over_image(
                text = self.search_query,
                x_px = self.search_bar_x + HistoryConstants.SEARCH_BAR_PADDING.value,
                y_px = self.search_bar_y + HistoryConstants.SEARCH_BAR_PADDING.value,
                screen_w = ViewConstants.WINDOW_WIDTH.value,
                screen_h = ViewConstants.WINDOW_HEIGHT.value,
                color = HistoryConstants.SEARCH_TEXT_COLOR.value
            )
        else:
            # Draw placeholder image based on current view
            if self.current_view == "summary":
                placeholder_image = self.search_placeholder_summary_image
            else:
                placeholder_image = self.search_placeholder_detail_image

            # Center placeholder image in search bar
            width = placeholder_image[1].width/HistoryConstants.SCALE_PLACEHOLDER_IMAGE.value
            height = placeholder_image[1].height/HistoryConstants.SCALE_PLACEHOLDER_IMAGE.value
            placeholder_x = self.search_bar_x + (HistoryConstants.SEARCH_BAR_WIDTH.value // 2) - (width // 2)
            placeholder_y = self.search_bar_y + (HistoryConstants.SEARCH_BAR_HEIGHT.value // 2) - (height // 2)

            draw_texture(
                placeholder_image[0],
                placeholder_x,
                placeholder_y,
                width,
                height
            )

    def draw_load_more_button(self, x, y):
        """Draw load more button below detail table."""
        self.load_more_btn_x = x
        self.load_more_btn_y = y

        # Draw button texture
        draw_texture(
            self.load_more_btn_texture[0],
            self.load_more_btn_x,
            self.load_more_btn_y,
            HistoryConstants.LOAD_MORE_BTN_WIDTH.value,
            HistoryConstants.LOAD_MORE_BTN_HEIGHT.value
        )

        # Draw border around button
        border_thickness = HistoryConstants.LOAD_MORE_BTN_BORDER_THICKNESS.value
        border_color = HistoryConstants.LOAD_MORE_BTN_BORDER_COLOR.value
        btn_width = HistoryConstants.LOAD_MORE_BTN_WIDTH.value
        btn_height = HistoryConstants.LOAD_MORE_BTN_HEIGHT.value

        # Top border
        draw_rect(self.load_more_btn_x, self.load_more_btn_y, btn_width, border_thickness, border_color)
        # Bottom border
        draw_rect(self.load_more_btn_x, self.load_more_btn_y + btn_height - border_thickness, btn_width, border_thickness, border_color)
        # Left border
        draw_rect(self.load_more_btn_x, self.load_more_btn_y, border_thickness, btn_height, border_color)
        # Right border
        draw_rect(self.load_more_btn_x + btn_width - border_thickness, self.load_more_btn_y, border_thickness, btn_height, border_color)

    @property
    def title_width(self):
        # Calculate title width based on image
        return self.title_image[1].width

    @property
    def title_x(self):
        # Calculate title X position for centering
        return 100 + (ViewConstants.CARD_WIDTH.value + ViewConstants.SIDEBAR_WIDTH.value)/ 2 - self.title_width / 2

    def draw_title(self):
        # Draw title as image
        title_x = self.title_x
        title_y = HistoryConstants.START_Y.value

        draw_texture(
            self.title_image[0],
            title_x,
            title_y,
            self.title_width,
            self.title_image[1].height
        )

    def draw_lifetime_stats(self, x, y):
        """Draw bulleted list of file extensions organized.

        Parameters
        ----------
        x : float
            X position for text.
        y : float
            Y position for text.

        Returns
        -------
        float
            Height of the drawn text.
        """
        # Get lifetime statistics
        lifetime_stats = self.db.get_lifetime_stats()
        font = self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.TEXT_SIZE.value)
        if not lifetime_stats:
            return 0

        # Draw bulleted list of extensions
        self.current_y = y
        self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.TEXT_SIZE.value)
        for extension, count in lifetime_stats.items():
            bullet_text = f"  • {count} {extension} files"
            self.text_renderer.draw_text_over_image(
                text = bullet_text,
                x_px = x,
                y_px = self.current_y,
                screen_w = ViewConstants.WINDOW_WIDTH.value,
                screen_h = ViewConstants.WINDOW_HEIGHT.value,
                color = HistoryConstants.TEXT_COLOR.value
            )
            self.current_y += HistoryConstants.TEXT_SIZE.value + HistoryConstants.BULLET_LINE_SPACING.value

        # Return total height
        return self.current_y - y

    def draw_lifetime_table(self, x, y):
        """Draw lifetime statistics as a table.

        Parameters
        ----------
        x : float
            X position for table.
        y : float
            Y position for table.

        Returns
        -------
        float
            Height of the drawn table.
        """
        # Get lifetime statistics
        lifetime_stats = self.db.get_lifetime_stats()

        if not lifetime_stats:
            return 0

        # Prepare table data with cell truncation
        lifetime_headers = HistoryConstants.LIFETIME_HEADERS.value
        lifetime_data = []
        max_chars = HistoryConstants.MAX_CELL_CHARS.value
        truncation_symbol = HistoryConstants.TRUNCATION_SYMBOL.value
        for extension, count in lifetime_stats.items():
            ext_truncated = extension[:max_chars] + truncation_symbol if len(extension) > max_chars else extension
            count_truncated = str(count)[:max_chars] + truncation_symbol if len(str(count)) > max_chars else str(count)
            lifetime_data.append([ext_truncated, count_truncated])

        num_rows = len(lifetime_data)

        # Calculate dynamic column widths
        font_size = HistoryConstants.TEXT_SIZE.value
        lifetime_col_widths = calculate_column_widths(
            headers = lifetime_headers,
            data = lifetime_data,
            font_size = font_size,
            padding = HistoryConstants.TABLE_PADDING.value,
            font_type = self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, font_size)
        )

        # Calculate total table width based on columns
        table_width = lifetime_col_widths[-1] + HistoryConstants.TABLE_PADDING.value * 2

        x = self.title_x + (self.title_width / 2) - (table_width) / 2
        # Ensure table doesn't overlap with sidebar
        min_x = ViewConstants.SIDEBAR_WIDTH.value + 20
        x = max(x, min_x)

        table_height = (HistoryConstants.TABLE_HEADER_HEIGHT.value +
                       (num_rows * HistoryConstants.TABLE_ROW_HEIGHT.value))

        # Draw table shadow
        draw_table_shadow(x, y, table_width, table_height,
                         HistoryConstants.SHADOW_LAYERS.value, HistoryConstants.SHADOW_COLOR.value)

        # Draw table background
        draw_table_background(x, y, table_width, table_height,
                             HistoryConstants.TABLE_BG.value)

        # Draw header
        self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.TEXT_SIZE.value)
        draw_table_header(self.text_renderer, x, y, table_width,
                         HistoryConstants.TABLE_HEADER_HEIGHT.value, HistoryConstants.TABLE_PADDING.value,
                         lifetime_headers,
                         lifetime_col_widths,
                         HistoryConstants.TABLE_HEADER_BG.value, HistoryConstants.TEXT_SIZE.value,
                         HistoryConstants.TEXT_BLACK.value)

        # Clear row positions for this draw
        self.table_row_positions = []

        # Draw rows
        row_y = y + HistoryConstants.TABLE_HEADER_HEIGHT.value
        self.current_y = row_y
        for row_index, row_data in enumerate(lifetime_data):
            # Draw selection highlight if this row is selected
            self.draw_row(x, table_width, row_data, row_index, lifetime_col_widths)

        # Draw table borders
        draw_table_borders(x, y, table_width, table_height,
                          HistoryConstants.TABLE_BORDER_WIDTH.value, HistoryConstants.TABLE_BORDER.value,
                          header_height=HistoryConstants.TABLE_HEADER_HEIGHT.value,
                          column_widths=lifetime_col_widths)

        return table_height

    def get_summary_data(self, filtered_sessions, num_summary_rows):
        summary_data = []
        max_chars = HistoryConstants.MAX_CELL_CHARS.value
        truncation_symbol = HistoryConstants.TRUNCATION_SYMBOL.value
        for entry in filtered_sessions[:num_summary_rows]:
            timestamp = datetime.fromisoformat(entry['organized_at'])
            time_str = timestamp.strftime("%Y-%m-%d %I:%M %p")
            folder_path = entry['folder_path']

            # Truncate each cell (folder path truncates from beginning with symbol at start)
            time_truncated = time_str[:max_chars] + truncation_symbol if len(time_str) > max_chars else time_str
            folder_truncated = truncation_symbol + folder_path[-max_chars:] if len(folder_path) > max_chars else folder_path
            files_truncated = str(entry['files_moved'])[:max_chars] + truncation_symbol if len(str(entry['files_moved'])) > max_chars else str(entry['files_moved'])

            summary_data.append([time_truncated, folder_truncated, files_truncated])
        return summary_data

    def draw_row(self, summary_table_x, summary_table_width, row_data, row_index, summary_col_widths):
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)
        # Draw selection highlight if this row is selected
        if self.selected_row_index == row_index:
            draw_rect(summary_table_x, self.current_y, summary_table_width,
                        HistoryConstants.TABLE_ROW_HEIGHT.value,
                        HistoryConstants.SELECTED_ROW_BG.value)

        draw_table_row(self.text_renderer, summary_table_x, self.current_y,
                        HistoryConstants.TABLE_ROW_HEIGHT.value, HistoryConstants.TABLE_PADDING.value,
                        row_data,  # Just the text data
                        summary_col_widths,
                        HistoryConstants.TEXT_SIZE.value,
                        HistoryConstants.TEXT_COLOR.value)

        # Store row position for click detection
        self.table_row_positions.append((self.current_y, HistoryConstants.TABLE_ROW_HEIGHT.value, row_data))
        self.current_y += HistoryConstants.TABLE_ROW_HEIGHT.value



    def draw_summary_table(self, summary_table_x, summary_table_y):
        # TABLE 1: Summary Stats (Sessions Overview)

        # Get filtered sessions based on search
        filtered_sessions = self.search_sessions(self.search_query)
        num_summary_rows = min(self.MAX_SUMMARY_ROWS, len(filtered_sessions))

        if num_summary_rows == 0:
            return 0

        # Prepare summary data for width calculation with cell truncation
        summary_headers = HistoryConstants.SUMMARY_HEADERS.value
        summary_data = self.get_summary_data(filtered_sessions, num_summary_rows)

        # Calculate dynamic column widths
        font_size = HistoryConstants.TEXT_SIZE.value
        summary_col_widths = calculate_column_widths(
            summary_headers, summary_data,
            font_size,
            HistoryConstants.TABLE_PADDING.value,
            self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, font_size)
        )

        # Calculate total table width based on columns
        summary_table_width = summary_col_widths[-1] + HistoryConstants.TABLE_PADDING.value * 2
        summary_table_x = self.title_x + (self.title_width / 2) - (summary_table_width) / 2

        # Ensure table doesn't overlap with sidebar
        min_x = ViewConstants.SIDEBAR_WIDTH.value + 20
        summary_table_x = max(summary_table_x, min_x)
        summary_table_height = (HistoryConstants.TABLE_HEADER_HEIGHT.value +
                               (num_summary_rows * HistoryConstants.TABLE_ROW_HEIGHT.value))

        # Draw summary table shadow
        draw_table_shadow(summary_table_x, summary_table_y, summary_table_width, summary_table_height,
                         HistoryConstants.SHADOW_LAYERS.value, HistoryConstants.SHADOW_COLOR.value)

        # Draw summary table background
        draw_table_background(summary_table_x, summary_table_y, summary_table_width, summary_table_height,
                             HistoryConstants.TABLE_BG.value)

        # Draw summary header
        self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.TEXT_SIZE.value)
        draw_table_header(self.text_renderer, summary_table_x, summary_table_y, summary_table_width,
                         HistoryConstants.TABLE_HEADER_HEIGHT.value, HistoryConstants.TABLE_PADDING.value,
                         summary_headers,
                         summary_col_widths,
                         HistoryConstants.TABLE_HEADER_BG.value, HistoryConstants.TEXT_SIZE.value,
                         HistoryConstants.TEXT_BLACK.value)

        # Clear row positions for this draw
        self.table_row_positions = []

        # Draw summary rows
        self.current_y = summary_table_y + HistoryConstants.TABLE_HEADER_HEIGHT.value
        for row_index, row_data in enumerate(summary_data):
            self.draw_row(summary_table_x, summary_table_width, row_data, row_index, summary_col_widths)

        # Draw summary table borders
        draw_table_borders(summary_table_x, summary_table_y, summary_table_width, summary_table_height,
                          HistoryConstants.TABLE_BORDER_WIDTH.value, HistoryConstants.TABLE_BORDER.value,
                          header_height=HistoryConstants.TABLE_HEADER_HEIGHT.value,
                          column_widths=summary_col_widths)

        # Draw load more button if there are more summary rows
        if len(filtered_sessions) > self.MAX_SUMMARY_ROWS:
            detail_table_bottom = self.current_y
            self.draw_load_more_button(summary_table_x, detail_table_bottom + HistoryConstants.VERTICAL_SPACING.value)

        return summary_table_height

    def get_detail_data(self, file_moves):
        detail_data = []
        max_chars = HistoryConstants.MAX_CELL_CHARS.value
        truncation_symbol = HistoryConstants.TRUNCATION_SYMBOL.value
        for move in file_moves:
            time_24 = move['time']
            time_obj = datetime.strptime(time_24, "%H:%M:%S")
            time_12 = time_obj.strftime("%I:%M %p")

            # Truncate each cell with truncation symbol
            filename_truncated = move['filename'][:max_chars] + truncation_symbol if len(move['filename']) > max_chars else move['filename']
            ext_truncated = move['extension'][:max_chars] + truncation_symbol if len(move['extension']) > max_chars else move['extension']
            date_truncated = move['date'][:max_chars] + truncation_symbol if len(move['date']) > max_chars else move['date']
            time_truncated = time_12[:max_chars] + truncation_symbol if len(time_12) > max_chars else time_12

            detail_data.append([filename_truncated, ext_truncated, date_truncated, time_truncated])
        return detail_data

    def draw_detail_table(self, detail_table_x, detail_table_y):

        # Get filtered file moves based on search
        self.filtered_file_moves = self.search_file_moves(self.search_query)
        file_moves = self.filtered_file_moves[:self.detail_rows_to_show]
        num_detail_rows = len(file_moves)

        if num_detail_rows == 0:
            return 0

        if num_detail_rows > 0:
            # Prepare detail data for width calculation with cell truncation
            detail_headers = HistoryConstants.DETAIL_HEADERS.value
            detail_data = self.get_detail_data(file_moves)

            # Calculate dynamic column widths
            font_size = HistoryConstants.TEXT_SIZE.value
            detail_col_widths = calculate_column_widths(
                detail_headers, detail_data,
                font_size,
                HistoryConstants.TABLE_PADDING.value,
                self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, font_size)
            )

            # Calculate total table width based on columns
            detail_table_width = detail_col_widths[-1] + HistoryConstants.TABLE_PADDING.value * 2
            # Center the table horizontally within the card
            detail_table_x = self.title_x + (self.title_width / 2) - (detail_table_width) / 2
            # Ensure table doesn't overlap with sidebar
            min_x = ViewConstants.SIDEBAR_WIDTH.value + 20
            detail_table_x = max(detail_table_x, min_x)
            detail_table_height = (HistoryConstants.TABLE_HEADER_HEIGHT.value +
                                  (num_detail_rows * HistoryConstants.TABLE_ROW_HEIGHT.value))

            # Draw detail table shadow
            draw_table_shadow(detail_table_x, detail_table_y, detail_table_width, detail_table_height,
                             HistoryConstants.SHADOW_LAYERS.value, HistoryConstants.SHADOW_COLOR.value)

            # Draw detail table background
            draw_table_background(detail_table_x, detail_table_y, detail_table_width, detail_table_height,
                                 HistoryConstants.TABLE_BG.value)

            # Draw detail header
            self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.TEXT_SIZE.value)
            draw_table_header(self.text_renderer, detail_table_x, detail_table_y, detail_table_width,
                             HistoryConstants.TABLE_HEADER_HEIGHT.value, HistoryConstants.TABLE_PADDING.value,
                             detail_headers,
                             detail_col_widths,
                             HistoryConstants.TABLE_HEADER_BG.value, HistoryConstants.TEXT_SIZE.value,
                             HistoryConstants.TEXT_BLACK.value)

            # Clear row positions for this draw
            self.table_row_positions = []

            # Draw detail rows
            self.current_y = detail_table_y + HistoryConstants.TABLE_HEADER_HEIGHT.value
            for row_index, row_data in enumerate(detail_data):
                self.draw_row(detail_table_x, detail_table_width, row_data, row_index, detail_col_widths)

            # Draw detail table borders
            draw_table_borders(detail_table_x, detail_table_y, detail_table_width, detail_table_height,
                              HistoryConstants.TABLE_BORDER_WIDTH.value, HistoryConstants.TABLE_BORDER.value,
                              header_height=HistoryConstants.TABLE_HEADER_HEIGHT.value,
                              column_widths=detail_col_widths)

            # Store bottom position for load more button
            detail_table_bottom = detail_table_y + detail_table_height

            # Draw load more button if there are more rows to show
            if num_detail_rows and self.detail_rows_to_show < len(self.filtered_file_moves):
                self.draw_load_more_button(detail_table_x, detail_table_bottom + HistoryConstants.VERTICAL_SPACING.value)

            return num_detail_rows

    def draw_subtitle(self):
        """Draw subtitle showing total files organized."""
        # Position subtitle below title
        font = self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.SUBTITLE_SIZE.value)
        width = calculate_text_width(HistoryConstants.SUBTITLE_TEXT.value, HistoryConstants.SUBTITLE_SIZE.value, font, HistoryConstants.SUBTITLE_LETTER_SPACING.value)*1
        
        title_width = self.title_width
        title_x = self.title_x

        subtitle_y = HistoryConstants.START_Y.value + HistoryConstants.TITLE_SIZE.value + HistoryConstants.SUBTITLE_SPACING.value+10
        subtitle_x = self.title_x + (title_width // 2) - (width // 2)
        # Get total files organized
        total_files = self.db.get_total_files_organized()

        # Check if we hit the database maximum
        if total_files >= self.db.MAX:
            subtitle_text = f"You've organized a total of {self.db.MAX}+ files!"
        else:
            subtitle_text = f"You've organized a total of {total_files} files!"

        # Draw subtitle with background-matching color
        self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.SUBTITLE_SIZE.value)
        offsets = get_offsets(HistoryConstants.THICKNESS.value)
        for dx, dy in offsets:
            self.text_renderer.draw_text_over_image(
                text = subtitle_text,
                x_px = subtitle_x + dx,
                y_px = subtitle_y + dy,
                screen_w = ViewConstants.WINDOW_WIDTH.value,
                screen_h = ViewConstants.WINDOW_HEIGHT.value,
                color = self.subtitle_color
            )
        return

    def draw_detail_button(self, DETAIL_BTN_X, font):
        # Detail button
        w_detail = calculate_text_width(HistoryConstants.DETAIL_BTN_TEXT.value, HistoryConstants.BUTTON_TEXT_SIZE.value, font)

        draw_button_cutout(
            self.text_renderer,
            self.background.texture_id,
            DETAIL_BTN_X,
            HistoryConstants.BUTTONS_Y.value,
            HistoryConstants.BUTTON_WIDTH.value,
            HistoryConstants.BUTTON_HEIGHT.value,
            HistoryConstants.DETAIL_BTN_TEXT.value,
            w_detail,
            font,
            HistoryConstants.DETAIL_TEXT_OFFSET_X.value,
            HistoryConstants.BUTTON_TEXT_OFFSET_Y.value,
            HistoryConstants.BUTTON_TEXT_SIZE.value,
            HistoryConstants.BUTTON_TEXT_THICKNESS.value,
            HistoryConstants.BUTTON_TEXT_ON_TEXTURE.value,
            HistoryConstants.BUTTON_SHADOW_COLOR.value
        )

    def draw_buttons(self):
        """Draw all three cutout buttons."""
        # Lifetime button
        font = self.text_renderer.get_font(ViewConstants.FONT_TYPE.value, HistoryConstants.BUTTON_TEXT_SIZE.value)
        w_lifetime = calculate_text_width(HistoryConstants.LIFETIME_BTN_TEXT.value, HistoryConstants.BUTTON_TEXT_SIZE.value, font)
        
        LIFETIME_BTN_X = self.title_x + (self.title_width / 2) - (HistoryConstants.BUTTON_WIDTH.value) / 2
        self.lifetime_btn_x = LIFETIME_BTN_X  # Store for click detection

        DETAIL_BTN_X = LIFETIME_BTN_X - HistoryConstants.BUTTON_WIDTH.value - HistoryConstants.BUTTON_SPACING.value
        self.detail_btn_x = DETAIL_BTN_X  # Store for click detection

        SUMMARY_BTN_X = LIFETIME_BTN_X + HistoryConstants.BUTTON_WIDTH.value + HistoryConstants.BUTTON_SPACING.value
        self.summary_btn_x = SUMMARY_BTN_X  # Store for click detection

        draw_button_cutout(
            self.text_renderer,
            self.background.texture_id,
            LIFETIME_BTN_X,
            HistoryConstants.BUTTONS_Y.value,
            HistoryConstants.BUTTON_WIDTH.value,
            HistoryConstants.BUTTON_HEIGHT.value,
            HistoryConstants.LIFETIME_BTN_TEXT.value,
            w_lifetime,
            font,
            HistoryConstants.LIFETIME_TEXT_OFFSET_X.value,
            HistoryConstants.BUTTON_TEXT_OFFSET_Y.value,
            HistoryConstants.BUTTON_TEXT_SIZE.value,
            HistoryConstants.BUTTON_TEXT_THICKNESS.value,
            HistoryConstants.BUTTON_TEXT_ON_TEXTURE.value,
            HistoryConstants.BUTTON_SHADOW_COLOR.value
        )

        self.draw_detail_button(DETAIL_BTN_X, font)

        # Summary button
        self.draw_summary_button(SUMMARY_BTN_X, font)

    def draw_summary_button(self, SUMMARY_BTN_X, font):
        w_summary = calculate_text_width(HistoryConstants.SUMMARY_BTN_TEXT.value, HistoryConstants.BUTTON_TEXT_SIZE.value, font)
        draw_button_cutout(
            self.text_renderer,
            self.background.texture_id,
            SUMMARY_BTN_X,
            HistoryConstants.BUTTONS_Y.value,
            HistoryConstants.BUTTON_WIDTH.value,
            HistoryConstants.BUTTON_HEIGHT.value,
            HistoryConstants.SUMMARY_BTN_TEXT.value,
            w_summary,
            font,
            HistoryConstants.SUMMARY_TEXT_OFFSET_X.value,
            HistoryConstants.BUTTON_TEXT_OFFSET_Y.value,
            HistoryConstants.BUTTON_TEXT_SIZE.value,
            HistoryConstants.BUTTON_TEXT_THICKNESS.value,
            HistoryConstants.BUTTON_TEXT_ON_TEXTURE.value,
            HistoryConstants.BUTTON_SHADOW_COLOR.value
        )

    def draw(self):
        """Draw the history screen with three tables: lifetime stats, summary stats, and detailed file moves."""

        self.draw_title()
        self.draw_subtitle()
        self.draw_buttons()

        if not self.history_entries:
            return # Nothing more to draw - DO NOT CHANGE

        # Calculate Y position for content below buttons
        content_start_y = HistoryConstants.BUTTONS_Y.value + HistoryConstants.BUTTON_HEIGHT.value + 20

        
        if self.current_view == "lifetime":
            # Show only lifetime stats table
            lifetime_table_x = HistoryConstants.LIFETIME_TABLE_X_OFFSET.value 
            lifetime_table_y = content_start_y
            self.draw_lifetime_table(lifetime_table_x, lifetime_table_y)

        elif self.current_view == "summary":
            # Show search bar and summary stats table
            self.search_bar_y = content_start_y
            self.draw_search_bar()
            
            summary_table_x = HistoryConstants.START_X.value
            summary_table_y = self.search_bar_y + HistoryConstants.SEARCH_BAR_HEIGHT.value + 20
            summary_table_height = self.draw_summary_table(summary_table_x, summary_table_y)


        elif self.current_view == "detail":
            # Show search bar, detail table, and load more button
            self.search_bar_y = content_start_y
            self.draw_search_bar()

            detail_table_x = HistoryConstants.START_X.value
            detail_table_y = self.search_bar_y + HistoryConstants.SEARCH_BAR_HEIGHT.value + 20
            num_detail_rows = self.draw_detail_table(detail_table_x, detail_table_y)

    def handle_click(self, x: float, y: float) -> bool:
        """Handle mouse clicks on buttons, search bar, table rows, and load more button."""
        # Check button clicks
        # Lifetime button
        if (self.lifetime_btn_x <= x <= self.lifetime_btn_x + HistoryConstants.BUTTON_WIDTH.value and
            HistoryConstants.BUTTONS_Y.value <= y <= HistoryConstants.BUTTONS_Y.value + HistoryConstants.BUTTON_HEIGHT.value):
            self.current_view = "lifetime"
            self.selected_row_index = None
            self.selected_row_data = None
            return False

        # Detail button
        if (self.detail_btn_x <= x <= self.detail_btn_x + HistoryConstants.BUTTON_WIDTH.value and
            HistoryConstants.BUTTONS_Y.value <= y <= HistoryConstants.BUTTONS_Y.value + HistoryConstants.BUTTON_HEIGHT.value):
            self.current_view = "detail"
            self.selected_row_index = None
            self.selected_row_data = None
            return False

        # Summary button
        if (self.summary_btn_x <= x <= self.summary_btn_x + HistoryConstants.BUTTON_WIDTH.value and
            HistoryConstants.BUTTONS_Y.value <= y <= HistoryConstants.BUTTONS_Y.value + HistoryConstants.BUTTON_HEIGHT.value):
            self.current_view = "summary"
            self.selected_row_index = None
            self.selected_row_data = None
            return False

        # Check search bar click (only if visible in current view)
        if self.current_view in ["detail", "summary"]:
            if (self.search_bar_x <= x <= self.search_bar_x + HistoryConstants.SEARCH_BAR_WIDTH.value and
                self.search_bar_y <= y <= self.search_bar_y + HistoryConstants.SEARCH_BAR_HEIGHT.value):
                self.search_focused = True
                return False
            else:
                self.search_focused = False

        # Check table row clicks
        for row_index, (row_y, row_height, row_data) in enumerate(self.table_row_positions):
            if row_y <= y <= row_y + row_height:
                # Row clicked - select it
                self.selected_row_index = row_index
                self.selected_row_data = row_data
                return False

        # Check load more button click
        if hasattr(self, 'load_more_btn_x'):
            if (self.load_more_btn_x <= x <= self.load_more_btn_x + HistoryConstants.LOAD_MORE_BTN_WIDTH.value and
                self.load_more_btn_y <= y <= self.load_more_btn_y + HistoryConstants.LOAD_MORE_BTN_HEIGHT.value):
                # Load more rows based on current view
                if self.current_view == "detail":
                    self.detail_rows_to_show += HistoryConstants.LOAD_MORE_INCREMENT.value
                elif self.current_view == "summary":
                    self.MAX_SUMMARY_ROWS += HistoryConstants.LOAD_MORE_INCREMENT.value
                return False

        return False

    def handle_mouse_move(self, x: float, y: float):
        """Handle mouse movement."""
        pass

    def handle_key(self, key, scancode, action, mods, window=None):
        """Handle keyboard input for search bar and row copying."""

        # Only process key press and repeat events
        if action == glfw.PRESS or action == glfw.REPEAT:
            # Handle Ctrl+C when a row is selected (copy row data)
            if key == ord('C') and mods & glfw.MOD_CONTROL and window and self.selected_row_data:
                # Format row data as tab-separated values
                row_text = "\t".join(str(cell) for cell in self.selected_row_data)
                glfw.set_clipboard_string(window, row_text)
                return

            # Search bar focused handling
            if self.search_focused:
                # Handle Ctrl+V (paste)
                if key == ord('V') and mods & glfw.MOD_CONTROL and window:
                    clipboard_text = glfw.get_clipboard_string(window)
                    if clipboard_text:
                        self.search_query += clipboard_text
                        self.detail_rows_to_show = HistoryConstants.DETAIL_TABLE_INITIAL_ROWS.value

                # Handle Ctrl+C (copy search query)
                elif key == ord('C') and mods & glfw.MOD_CONTROL and window and self.search_query:
                    glfw.set_clipboard_string(window, self.search_query)

                # Handle backspace
                elif key == glfw.KEY_BACKSPACE:
                    self.search_query = self.search_query[:-1]
                    self.detail_rows_to_show = HistoryConstants.DETAIL_TABLE_INITIAL_ROWS.value  # Reset pagination

                # Handle escape (clear search)
                elif key == glfw.KEY_ESCAPE:
                    self.search_query = ""
                    self.search_focused = False
                    self.detail_rows_to_show = HistoryConstants.DETAIL_TABLE_INITIAL_ROWS.value

                # Handle enter (blur search)
                elif key == glfw.KEY_ENTER:
                    self.search_focused = False

                # Handle numpad numbers (320-329 are KP_0 through KP_9)
                elif 320 <= key <= 329:
                    numpad_digit = str(key - 320)
                    self.search_query += numpad_digit
                    self.detail_rows_to_show = HistoryConstants.DETAIL_TABLE_INITIAL_ROWS.value  # Reset pagination

                # Handle printable characters
                elif 32 <= key <= 126:  # Printable ASCII range
                    char = chr(key)
                    # Handle shift for uppercase
                    if mods & glfw.MOD_SHIFT:
                        self.search_query += char.upper()
                    else:
                        self.search_query += char.lower()
                    self.detail_rows_to_show = HistoryConstants.DETAIL_TABLE_INITIAL_ROWS.value  # Reset pagination

    def get_data(self):
        """Return data to pass to next view.

        Returns
        -------
        None
            History doesn't pass data forward.
        """
        return None

    def get_content_height(self) -> float:
        """Calculate total content height for scroll calculation.

        Returns:
            float: Total height of all content in pixels.
        """
        total_height = 60  # Title
        total_height += 40  # Subtitle
        total_height += HistoryConstants.SEARCH_BAR_HEIGHT.value + 20  # Search bar + spacing

        if not self.history_entries:
            return total_height + 60  # "No history" message

        # Detail table
        total_height += HistoryConstants.DETAIL_TABLE_Y_SPACING.value
        num_detail_rows = len(self.filtered_file_moves[:self.detail_rows_to_show])
        detail_height = HistoryConstants.TABLE_HEADER_HEIGHT.value + (num_detail_rows * HistoryConstants.TABLE_ROW_HEIGHT.value)
        total_height += detail_height

        # Load more button if visible
        if self.detail_rows_to_show < len(self.filtered_file_moves):
            total_height += HistoryConstants.LOAD_MORE_BTN_HEIGHT.value + HistoryConstants.LOAD_BTN_OFFSET.value

        # Lifetime stats (bulleted list only)
        total_height += HistoryConstants.LIFETIME_TO_SUMMARY_SPACING.value
        lifetime_stats = self.db.get_lifetime_stats()
        if lifetime_stats:
            # Each bullet line
            num_lifetime_items = len(lifetime_stats)
            lifetime_height = num_lifetime_items * (HistoryConstants.TEXT_SIZE.value + HistoryConstants.BULLET_LINE_SPACING.value)
            total_height += lifetime_height

        # Summary table
        total_height += HistoryConstants.LIFETIME_TO_SUMMARY_SPACING.value
        num_summary_rows = min(self.MAX_SUMMARY_ROWS, len(self.history_entries))
        summary_height = HistoryConstants.TABLE_HEADER_HEIGHT.value + (num_summary_rows * HistoryConstants.TABLE_ROW_HEIGHT.value)
        total_height += summary_height

        return total_height

    def cleanup(self):
        """Cleanup resources."""
        self.db.close()
