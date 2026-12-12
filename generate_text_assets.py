"""Generate text asset files with actual sampled background colors."""
from pathlib import Path
from view_constants import ViewConstants
from helpers import resource_path, calculate_text_width
from PIL import Image, ImageFont
from welcome import WelcomeConstants
from organizer import OrganizerConstants
from preview import PreviewConstants
from history import HistoryConstants
from eula import EulaConstants

class BackgroundSampler:
    """Simplified background color sampler without OpenGL."""
    def __init__(self, image_path):
        self.image = Image.open(image_path).convert('RGBA')
        self.image_width, self.image_height = self.image.size
        # Background dimensions match card area
        self.bg_x = ViewConstants.CARD_X.value
        self.bg_y = ViewConstants.CARD_Y.value
        self.bg_width = ViewConstants.CARD_WIDTH.value
        self.bg_height = ViewConstants.CARD_HEIGHT.value

    def sample_color_at(self, screen_x, screen_y):
        """Sample the background color at a screen position."""
        # Transform screen coordinates to image coordinates
        img_x = int((screen_x - self.bg_x) * (self.image_width / self.bg_width))
        img_y = int((screen_y - self.bg_y) * (self.image_height / self.bg_height))

        # Clamp to image bounds
        img_x = max(0, min(img_x, self.image_width - 1))
        img_y = max(0, min(img_y, self.image_height - 1))

        # Get pixel color (RGBA)
        color = self.image.getpixel((img_x, img_y))
        return color[:3]  # Return RGB only

def rgb_to_string(color_tuple):
    """Convert color tuple to readable RGB string."""
    if isinstance(color_tuple, tuple) and len(color_tuple) >= 3:
        r, g, b = color_tuple[0], color_tuple[1], color_tuple[2]
        # Handle both 0-255 and 0-1 ranges
        if r <= 1.0 and g <= 1.0 and b <= 1.0:
            return f"RGB {int(r*255)}, {int(g*255)}, {int(b*255)}"
        else:
            return f"RGB {int(r)}, {int(g)}, {int(b)}"
    return "RGB 0, 0, 0"

def main():
    # Load background (without OpenGL)
    background = BackgroundSampler(resource_path('Assets/background_8.png'))

    # Load fonts for width calculations
    try:
        title_font_path = resource_path(ViewConstants.FONT_TYPE.value)
        title_font = ImageFont.truetype(title_font_path, WelcomeConstants.TITLE_SIZE.value)
        subtitle_font = ImageFont.truetype(title_font_path, WelcomeConstants.SUBTITLE_SIZE.value)
        eula_font = ImageFont.truetype(title_font_path, WelcomeConstants.EULA_SIZE.value)
        feature_title_font = ImageFont.truetype(title_font_path, WelcomeConstants.FEATURE_TITLE_SIZE.value)
        organizer_title_font = ImageFont.truetype(title_font_path, OrganizerConstants.TITLE_SIZE.value)
    except Exception as e:
        print(f"Error loading fonts: {e}")
        return

    # ===== WELCOME SCREEN =====
    welcome_content = "WELCOME SCREEN TEXT ASSETS\n"
    welcome_content += "==========================\n\n"

    # Title
    title_width = calculate_text_width(WelcomeConstants.WELCOME_TITLE.value, WelcomeConstants.TITLE_SIZE.value, title_font, WelcomeConstants.LETTER_SPACING.value)
    title_x = ViewConstants.CARD_X.value + (ViewConstants.CARD_WIDTH.value // 2) - (title_width // 2)
    title_y = ViewConstants.CARD_Y.value + WelcomeConstants.TITLE_Y_OFFSET.value
    title_color = background.sample_color_at(int(title_x), int(title_y))

    welcome_content += "TITLE\n-----\n"
    welcome_content += f'Text: "{WelcomeConstants.WELCOME_TITLE.value}"\n'
    welcome_content += f"Color: {rgb_to_string(title_color)}\n"
    welcome_content += f"Size: {WelcomeConstants.TITLE_SIZE.value}px\n"
    welcome_content += f"Thickness: {WelcomeConstants.THICKNESS.value} (with offset pattern for bold effect)\n\n"

    # Subtitle
    subtitle_width = calculate_text_width(WelcomeConstants.WELCOME_SUBTITLE.value, WelcomeConstants.SUBTITLE_SIZE.value, subtitle_font, WelcomeConstants.SUBTITLE_LETTER_SPACING.value)
    subtitle_x = title_x - subtitle_width // 2 + (title_width // 2)
    subtitle_y = ViewConstants.CARD_Y.value + WelcomeConstants.SUBTITLE_Y_OFFSET.value
    subtitle_color = background.sample_color_at(int(subtitle_x), int(subtitle_y))

    welcome_content += "SUBTITLE\n--------\n"
    welcome_content += f'Text: "{WelcomeConstants.WELCOME_SUBTITLE.value}"\n'
    welcome_content += f"Color: {rgb_to_string(subtitle_color)}\n"
    welcome_content += f"Size: {WelcomeConstants.SUBTITLE_SIZE.value}px\n"
    welcome_content += f"Thickness: {WelcomeConstants.THICKNESS.value} (with offset pattern for bold effect)\n\n"

    # EULA
    eula_width = calculate_text_width(WelcomeConstants.EULA_TEXT.value, WelcomeConstants.EULA_SIZE.value, eula_font, 0)
    eula_x = ViewConstants.CARD_X.value + (ViewConstants.CARD_WIDTH.value - eula_width) // 2
    eula_y = ViewConstants.CARD_Y.value + WelcomeConstants.EULA_Y_OFFSET.value
    eula_color = background.sample_color_at(int(eula_x), int(eula_y))

    welcome_content += "EULA TEXT (PART 1 - REGULAR)\n-----------------------------\n"
    welcome_content += f'Text: "{WelcomeConstants.TEXT.value}"\n'
    welcome_content += f"Color: {rgb_to_string(eula_color)}\n"
    welcome_content += f"Size: {WelcomeConstants.EULA_SIZE.value}px\n\n"

    welcome_content += "EULA TEXT (PART 2 - LINK)\n--------------------------\n"
    welcome_content += f'Text: "{WelcomeConstants.TEXT_LINK_TEXT.value}"\n'
    welcome_content += f"Color: {rgb_to_string(WelcomeConstants.TEXT_LINK.value)}\n"
    welcome_content += f"Size: {WelcomeConstants.EULA_SIZE.value}px\n\n"

    # Feature card titles
    welcome_content += "FEATURE CARD TITLES\n-------------------\n"
    features = WelcomeConstants.FEATURES.value
    card_width = WelcomeConstants.FEATURE_CARD_WIDTH.value
    card_height = WelcomeConstants.FEATURE_CARD_HEIGHT.value
    gap = WelcomeConstants.FEATURE_CARD_GAP.value
    grid_width = (card_width * 3) + (gap * 2)
    start_x = ViewConstants.CARD_X.value + (ViewConstants.CARD_WIDTH.value - grid_width) // 2
    start_y = ViewConstants.CARD_Y.value + WelcomeConstants.FEATURES_START_Y.value

    for idx, (emoji, title, desc) in enumerate(features):
        row = idx // 3
        col = idx % 3
        x = start_x + (col * (card_width + gap))
        y = start_y + (row * (card_height + gap))
        feature_title_y = y - 18
        feature_color = background.sample_color_at(int(x + card_width // 2), int(feature_title_y))

        welcome_content += f'\n{idx + 1}. "{title}"\n'
        welcome_content += f"   Color: {rgb_to_string(feature_color)}\n"
        welcome_content += f"   Size: {WelcomeConstants.FEATURE_TITLE_SIZE.value}px\n"
        welcome_content += f"   Thickness: {WelcomeConstants.THICKNESS.value}\n"

    # Write welcome file
    with open("text_assets_welcome.txt", "w") as f:
        f.write(welcome_content)

    # ===== ORGANIZER SCREEN =====
    organizer_content = "ORGANIZER SCREEN TEXT ASSETS\n"
    organizer_content += "============================\n\n"

    # Title
    org_title_width = calculate_text_width(OrganizerConstants.TITLE_TEXT.value, OrganizerConstants.TITLE_SIZE.value, organizer_title_font, OrganizerConstants.TITLE_LETTER_SPACING.value)
    org_title_x = ViewConstants.CARD_X.value + (ViewConstants.CARD_WIDTH.value // 2) - (org_title_width // 2)
    org_title_y = OrganizerConstants.TITLE_Y.value
    org_title_color = background.sample_color_at(int(org_title_x), int(org_title_y))

    organizer_content += "TITLE\n-----\n"
    organizer_content += f'Text: "{OrganizerConstants.TITLE_TEXT.value}"\n'
    organizer_content += f"Color: {rgb_to_string(org_title_color)}\n"
    organizer_content += f"Size: {OrganizerConstants.TITLE_SIZE.value}px\n"
    organizer_content += f"Thickness: {OrganizerConstants.TITLE_THICKNESS.value} (with offset pattern for bold effect)\n\n"

    organizer_content += "PATH LABEL\n----------\n"
    organizer_content += f'Text: "{OrganizerConstants.PATH_LABEL_TEXT.value}"\n'
    organizer_content += f"Color: {rgb_to_string(OrganizerConstants.TEXT_LABEL.value)}\n"
    organizer_content += f"Size: {OrganizerConstants.LABEL_SIZE.value}px\n\n"

    organizer_content += "PLACEHOLDER TEXT\n----------------\n"
    organizer_content += f'Text: "{OrganizerConstants.PLACEHOLDER_TEXT.value}"\n'
    organizer_content += f"Color: {rgb_to_string(OrganizerConstants.TEXT_PLACEHOLDER.value)}\n"
    organizer_content += f"Size: {OrganizerConstants.TEXT_SIZE.value}px\n\n"

    organizer_content += "BROWSE BUTTON\n-------------\n"
    organizer_content += f'Text: "{OrganizerConstants.BROWSE_BTN_TEXT.value}"\n'
    organizer_content += f"Color: {rgb_to_string(OrganizerConstants.BUTTON_TEXT_ON_TEXTURE.value)}\n"
    organizer_content += f"Size: {OrganizerConstants.BUTTON_TEXT_SIZE.value}px\n"
    organizer_content += f"Thickness: {OrganizerConstants.BROWSE_BTN_TEXT_THICKNESS.value} (with offset pattern for bold effect)\n\n"

    organizer_content += "SELECTED PATH (User Input Display)\n----------------------------------\n"
    organizer_content += f"Color: {rgb_to_string(OrganizerConstants.INPUT_TEXT.value)}\n"
    organizer_content += f"Size: {OrganizerConstants.TEXT_SIZE.value}px\n"

    # Write organizer file
    with open("text_assets_organizer.txt", "w") as f:
        f.write(organizer_content)

    # ===== PREVIEW SCREEN =====
    preview_content = "PREVIEW SCREEN TEXT ASSETS\n"
    preview_content += "==========================\n\n"

    # Title
    preview_title_x = ViewConstants.CARD_X.value + PreviewConstants.START_X_OFFSET.value
    preview_title_y = ViewConstants.CARD_Y.value + PreviewConstants.TITLE_Y.value
    preview_title_color = background.sample_color_at(int(preview_title_x), int(preview_title_y))

    preview_content += "TITLE\n-----\n"
    preview_content += f'Text: "{PreviewConstants.TITLE_TEXT.value}"\n'
    preview_content += f"Color: {rgb_to_string(preview_title_color)}\n"
    preview_content += f"Size: {PreviewConstants.TITLE_SIZE.value}px\n"
    preview_content += f"Thickness: {PreviewConstants.TITLE_THICKNESS.value} (with offset pattern for bold effect)\n\n"

    preview_content += "TABLE HEADERS\n-------------\n"
    preview_content += f'Header 1: "{PreviewConstants.HEADER_FOLDER_TYPE.value}"\n'
    preview_content += f"Color: {rgb_to_string(PreviewConstants.TEXT_BLACK.value)}\n"
    preview_content += f"Size: {PreviewConstants.TEXT_SIZE.value}px\n\n"

    preview_content += f'Header 2: "{PreviewConstants.HEADER_FILES.value}"\n'
    preview_content += f"Color: {rgb_to_string(PreviewConstants.TEXT_BLACK.value)}\n"
    preview_content += f"Size: {PreviewConstants.TEXT_SIZE.value}px\n\n"

    preview_content += "TABLE DATA ROWS\n---------------\n"
    preview_content += "Data (folder names and counts):\n"
    preview_content += f"Color: {rgb_to_string(PreviewConstants.TEXT_PRIMARY.value)}\n"
    preview_content += f"Size: {PreviewConstants.TEXT_SIZE.value}px\n\n"

    preview_content += "TOTAL ROW\n---------\n"
    preview_content += f'Text: "{PreviewConstants.TOTAL_TEXT.value}"\n'
    preview_content += f"Color: {rgb_to_string(PreviewConstants.TEXT_BLACK.value)}\n"
    preview_content += f"Size: {PreviewConstants.TEXT_SIZE.value}px\n"

    # Write preview file
    with open("text_assets_preview.txt", "w") as f:
        f.write(preview_content)

    # ===== HISTORY SCREEN =====
    history_content = "HISTORY SCREEN TEXT ASSETS\n"
    history_content += "==========================\n\n"

    history_content += "TITLE\n-----\n"
    history_content += f'Text: "{HistoryConstants.TITLE_TEXT.value}"\n'
    history_content += f"Color: {rgb_to_string(HistoryConstants.TEXT_TITLE.value)}\n"
    history_content += f"Size: {HistoryConstants.TITLE_SIZE.value}px\n\n"

    # Subtitle
    hist_subtitle_y = HistoryConstants.START_Y.value + HistoryConstants.TITLE_SIZE.value + HistoryConstants.SUBTITLE_SPACING.value
    hist_subtitle_color = background.sample_color_at(int(HistoryConstants.START_X.value), int(hist_subtitle_y))

    history_content += "SUBTITLE\n--------\n"
    history_content += 'Text: "You\'ve organized a total of {number} files!"\n'
    history_content += f"Color: {rgb_to_string(hist_subtitle_color)}\n"
    history_content += f"Size: {HistoryConstants.SUBTITLE_SIZE.value}px\n"
    history_content += f"Thickness: {HistoryConstants.THICKNESS.value} (with offset pattern for bold effect)\n\n"

    history_content += "BUTTON TEXT (All on white textured buttons)\n"
    history_content += "--------------------------------------------\n"
    history_content += f'Button 1: "{HistoryConstants.LIFETIME_BTN_TEXT.value}"\n'
    history_content += f"Color: {rgb_to_string(HistoryConstants.BUTTON_TEXT_ON_TEXTURE.value)}\n"
    history_content += f"Size: {HistoryConstants.BUTTON_TEXT_SIZE.value}px\n"
    history_content += f"Thickness: {HistoryConstants.BUTTON_TEXT_THICKNESS.value} (with offset pattern for bold effect)\n\n"

    history_content += f'Button 2: "{HistoryConstants.DETAIL_BTN_TEXT.value}"\n'
    history_content += f"Color: {rgb_to_string(HistoryConstants.BUTTON_TEXT_ON_TEXTURE.value)}\n"
    history_content += f"Size: {HistoryConstants.BUTTON_TEXT_SIZE.value}px\n"
    history_content += f"Thickness: {HistoryConstants.BUTTON_TEXT_THICKNESS.value} (with offset pattern for bold effect)\n\n"

    history_content += f'Button 3: "{HistoryConstants.SUMMARY_BTN_TEXT.value}"\n'
    history_content += f"Color: {rgb_to_string(HistoryConstants.BUTTON_TEXT_ON_TEXTURE.value)}\n"
    history_content += f"Size: {HistoryConstants.BUTTON_TEXT_SIZE.value}px\n"
    history_content += f"Thickness: {HistoryConstants.BUTTON_TEXT_THICKNESS.value} (with offset pattern for bold effect)\n\n"

    history_content += "SEARCH BAR PLACEHOLDER (Detail View)\n"
    history_content += "------------------------------------\n"
    history_content += f'Text: "{HistoryConstants.SEARCH_PLACEHOLDER_TEXT.value}"\n'
    history_content += f"Color: {rgb_to_string(HistoryConstants.SEARCH_PLACEHOLDER_COLOR.value)}\n"
    history_content += f"Size: {HistoryConstants.TEXT_SIZE.value}px\n\n"

    history_content += "SEARCH BAR PLACEHOLDER (Summary View)\n"
    history_content += "-------------------------------------\n"
    history_content += f'Text: "{HistoryConstants.SEARCH_PLACEHOLDER_SUMMARY_TEXT.value}"\n'
    history_content += f"Color: {rgb_to_string(HistoryConstants.SEARCH_PLACEHOLDER_COLOR.value)}\n"
    history_content += f"Size: {HistoryConstants.TEXT_SIZE.value}px\n\n"

    history_content += "SEARCH BAR TEXT (User Input)\n"
    history_content += "----------------------------\n"
    history_content += f"Color: {rgb_to_string(HistoryConstants.SEARCH_TEXT_COLOR.value)}\n"
    history_content += f"Size: {HistoryConstants.TEXT_SIZE.value}px\n\n"

    history_content += "TABLE HEADERS (All tables use same style)\n"
    history_content += "-----------------------------------------\n"
    history_content += f"Color: {rgb_to_string(HistoryConstants.TEXT_BLACK.value)}\n"
    history_content += f"Size: {HistoryConstants.TEXT_SIZE.value}px\n\n"

    history_content += "Lifetime Headers:\n"
    for header in HistoryConstants.LIFETIME_HEADERS.value:
        history_content += f'  - "{header}"\n'

    history_content += "\nSummary Headers:\n"
    for header in HistoryConstants.SUMMARY_HEADERS.value:
        history_content += f'  - "{header}"\n'

    history_content += "\nDetail Headers:\n"
    for header in HistoryConstants.DETAIL_HEADERS.value:
        history_content += f'  - "{header}"\n'

    history_content += "\nTABLE DATA (All Tables)\n"
    history_content += "-----------------------\n"
    history_content += f"Color: {rgb_to_string(HistoryConstants.TEXT_COLOR.value)}\n"
    history_content += f"Size: {HistoryConstants.TEXT_SIZE.value}px\n"

    # Write history file
    with open("text_assets_history.txt", "w") as f:
        f.write(history_content)

    # ===== EULA SCREEN =====
    eula_content = "EULA SCREEN TEXT ASSETS\n"
    eula_content += "=======================\n\n"

    # Title
    eula_title_x = ViewConstants.CARD_X.value + EulaConstants.START_X_OFFSET.value
    eula_title_y = ViewConstants.CARD_Y.value + EulaConstants.TITLE_Y.value
    eula_title_color = background.sample_color_at(int(eula_title_x), int(eula_title_y))

    eula_content += "TITLE\n-----\n"
    eula_content += f'Text: "{EulaConstants.TITLE_TEXT.value}"\n'
    eula_content += f"Color: {rgb_to_string(eula_title_color)}\n"
    eula_content += f"Size: {EulaConstants.TITLE_SIZE.value}px\n"
    eula_content += f"Thickness: {EulaConstants.TITLE_THICKNESS.value} (with offset pattern for bold effect)\n\n"

    eula_content += "SECTION HEADINGS (All in blue)\n"
    eula_content += "-------------------------------\n"
    for heading, _ in EulaConstants.EULA_CONTENT.value:
        eula_content += f'Heading: "{heading}"\n'
    eula_content += f"Color: {rgb_to_string(EulaConstants.TEXT_HEADING.value)}\n"
    eula_content += f"Size: {EulaConstants.HEADING_SIZE.value}px\n\n"

    eula_content += "BODY TEXT (All content paragraphs)\n"
    eula_content += "-----------------------------------\n"
    eula_content += f"Color: {rgb_to_string(EulaConstants.TEXT_BODY.value)}\n"
    eula_content += f"Size: {EulaConstants.TEXT_SIZE.value}px\n\n"

    for heading, lines in EulaConstants.EULA_CONTENT.value:
        eula_content += f'{heading}:\n'
        for line in lines:
            eula_content += f'  - "{line}"\n'
        eula_content += '\n'

    # Write eula file
    with open("text_assets_eula.txt", "w") as f:
        f.write(eula_content)

    # ===== MENU SCREEN =====
    menu_content = "MENU SIDEBAR TEXT ASSETS\n"
    menu_content += "========================\n\n"
    menu_content += "All menu items have two states: ACTIVE and INACTIVE\n\n"

    from menu import MenuConstants

    for item in ["Welcome", "Organizer", "History", "Contact Support"]:
        menu_content += f'MENU ITEM: "{item}"\n'
        menu_content += "-" * (len(item) + 14) + "\n"
        menu_content += f"Active Color: {rgb_to_string(MenuConstants.ACTIVE_TEXT.value)}\n"
        menu_content += f"Inactive Color: {rgb_to_string(MenuConstants.INACTIVE_TEXT.value)}\n"
        menu_content += f"Size: {MenuConstants.BUTTON_TEXT_SIZE.value}px\n\n"

    # Write menu file
    with open("text_assets_menu.txt", "w") as f:
        f.write(menu_content)

    print("✓ Generated text_assets_welcome.txt")
    print("✓ Generated text_assets_organizer.txt")
    print("✓ Generated text_assets_preview.txt")
    print("✓ Generated text_assets_history.txt")
    print("✓ Generated text_assets_eula.txt")
    print("✓ Generated text_assets_menu.txt")
    print("\nAll text asset files created with actual sampled colors!")

if __name__ == "__main__":
    main()
