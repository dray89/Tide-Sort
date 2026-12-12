from enum import Enum
import gl_wrapper as gl
from helpers import draw_texture, get_offsets


class TextCutoutConstants(Enum):
    """Text cutout effect configuration constants."""
    # Rendering defaults
    EDGE_PIXELS = 1.0  # Alpha threshold for edge detection (1.0 = only fully opaque pixels pass, maximum sharpness)
    DEFAULT_THICKNESS = 1
    DEFAULT_LETTER_SPACING = 1
    DEFAULT_SUPERSAMPLE = True

    # Stencil buffer constants
    STENCIL_CLEAR_VALUE = 0
    STENCIL_REF_WRITE = 1  # Reference value when writing to stencil
    STENCIL_REF_READ = 1  # Reference value when reading from stencil
    STENCIL_MASK_ALL = 0xFF  # All bits enabled
    STENCIL_MASK_NONE = 0x00  # No bits enabled (read-only)

    # gl.enable/gl.disable cap parameter
    CAP_STENCIL_TEST = gl.GLConstants.STENCIL_TEST
    CAP_ALPHA_TEST = gl.GLConstants.ALPHA_TEST

    # gl.clear mask parameter
    MASK_STENCIL_BUFFER = gl.GLConstants.STENCIL_BUFFER_BIT

    # gl.stencil_func func parameter
    FUNC_ALWAYS = gl.GLConstants.ALWAYS  # Always pass stencil test
    FUNC_EQUAL = gl.GLConstants.EQUAL  # Pass if ref == stencil
    FUNC_GEQUAL = gl.GLConstants.GEQUAL  # Pass if ref >= stencil

    # gl.stencil_op parameters (sfail, dpfail, dppass)
    OP_KEEP = gl.GLConstants.KEEP  # Keep current stencil value
    OP_REPLACE = gl.GLConstants.REPLACE  # Replace with reference value

    # gl.color_mask parameters
    COLOR_WRITE_ENABLED = True
    COLOR_WRITE_DISABLED = False


class TextCutoutEffect:
    """Handles text cutout rendering that punches through to reveal background texture.

    This creates a true knockout effect where text acts as a window to see the
    actual background texture. As the background changes, the text updates automatically.
    """

    def __init__(self, background_texture_id: int, bg_x: float, bg_y: float, bg_width: float, bg_height: float):
        """Initialize text cutout effect with background texture information.

        Parameters
        ----------
        background_texture_id : int
            OpenGL texture ID for the background to reveal through text.
        bg_x : float
            X position of background region.
        bg_y : float
            Y position of background region.
        bg_width : float
            Width of background region.
        bg_height : float
            Height of background region.
        """
        self.background_texture_id = background_texture_id
        self.bg_x = bg_x
        self.bg_y = bg_y
        self.bg_width = bg_width
        self.bg_height = bg_height

    def draw_cutout_text(self, text_renderer, text: str, x: float, y: float, size: int,
                         thickness: int = None, letter_spacing: int = None,
                         supersample: bool = None):
        """Draw text by punching through the white card to reveal live background.

        Parameters
        ----------
        text_renderer : TextRenderer
            The text renderer to use for getting text shape.
        text : str
            The text to render as cutout.
        x : float
            X position to draw text.
        y : float
            Y position to draw text.
        size : int
            Font size in pixels.
        thickness : int, optional
            Number of times to render text with offset for thicker appearance.
        letter_spacing : int, optional
            Extra pixels between each letter.
        supersample : bool, optional
            Render at 2x resolution for crisper edges.

        """
        # Apply defaults
        if thickness is None:
            thickness = TextCutoutConstants.DEFAULT_THICKNESS.value
        if letter_spacing is None:
            letter_spacing = TextCutoutConstants.DEFAULT_LETTER_SPACING.value
        if supersample is None:
            supersample = TextCutoutConstants.DEFAULT_SUPERSAMPLE.value


        # Step 1: Create stencil mask where text will be
        gl.enable(TextCutoutConstants.CAP_STENCIL_TEST.value)
        gl.clear_stencil(int(TextCutoutConstants.STENCIL_CLEAR_VALUE.value))
        gl.clear(TextCutoutConstants.MASK_STENCIL_BUFFER.value)

        # Write 1 to stencil where we draw text
        gl.stencil_func(
            TextCutoutConstants.FUNC_ALWAYS.value,
            int(TextCutoutConstants.STENCIL_REF_WRITE.value),
            int(TextCutoutConstants.STENCIL_MASK_ALL.value)
        )
        gl.stencil_op(
            TextCutoutConstants.OP_KEEP.value,
            TextCutoutConstants.OP_KEEP.value,
            TextCutoutConstants.OP_REPLACE.value
        )
        gl.stencil_mask(int(TextCutoutConstants.STENCIL_MASK_ALL.value))

        # Disable color writing - only write to stencil buffer
        gl.color_mask(
            TextCutoutConstants.COLOR_WRITE_DISABLED.value,
            TextCutoutConstants.COLOR_WRITE_DISABLED.value,
            TextCutoutConstants.COLOR_WRITE_DISABLED.value,
            TextCutoutConstants.COLOR_WRITE_DISABLED.value
        )

        # Enable alpha test to discard transparent pixels (only opaque letter shapes write to stencil)
        gl.enable(TextCutoutConstants.CAP_ALPHA_TEST.value)
        gl.alpha_func(TextCutoutConstants.FUNC_GEQUAL.value, TextCutoutConstants.EDGE_PIXELS.value)

        # Draw text shape to stencil with thickness offsets
        offsets = get_offsets(thickness)
        for dx, dy in offsets:
            text_renderer.draw(
                text,
                x + dx,
                y + dy,
                size,
                color=(255, 255, 255, 255),
                letter_spacing=letter_spacing,
                supersample=supersample,

            )

        # Disable alpha test and re-enable color writing
        gl.disable(TextCutoutConstants.CAP_ALPHA_TEST.value)
        gl.color_mask(
            TextCutoutConstants.COLOR_WRITE_ENABLED.value,
            TextCutoutConstants.COLOR_WRITE_ENABLED.value,
            TextCutoutConstants.COLOR_WRITE_ENABLED.value,
            TextCutoutConstants.COLOR_WRITE_ENABLED.value
        )

        # Step 2: Redraw background texture ONLY where stencil == 1 (text areas)
        # This "punches holes" in the white card, revealing live background
        gl.stencil_func(
            TextCutoutConstants.FUNC_EQUAL.value,
            int(TextCutoutConstants.STENCIL_REF_READ.value),
            int(TextCutoutConstants.STENCIL_MASK_ALL.value)
        )
        gl.stencil_mask(int(TextCutoutConstants.STENCIL_MASK_NONE.value))  # Don't modify stencil anymore

        # Draw the entire background region - stencil ensures it only shows through text
        draw_texture(
            self.background_texture_id,
            self.bg_x,
            self.bg_y,
            self.bg_width,
            self.bg_height
        )

        # Step 3: Clean up stencil state
        gl.disable(TextCutoutConstants.CAP_STENCIL_TEST.value)
        gl.stencil_mask(int(TextCutoutConstants.STENCIL_MASK_ALL.value))
        gl.stencil_func(
            TextCutoutConstants.FUNC_ALWAYS.value,
            int(TextCutoutConstants.STENCIL_CLEAR_VALUE.value),
            int(TextCutoutConstants.STENCIL_MASK_ALL.value)
        )
