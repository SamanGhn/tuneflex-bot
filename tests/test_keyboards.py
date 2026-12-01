from music_bot.keyboards import (
    BTN_AUDIO_TOOLS,
    BTN_CANCEL,
    BTN_CONVERT_FORMAT,
    BTN_EXTRACT_AUDIO,
    BTN_FINISH,
    BTN_SEND_TRACK,
    BTN_SOUNDCLOUD,
    editor_reply_keyboard,
    main_reply_keyboard,
    soundcloud_edit_keyboard,
    tools_reply_keyboard,
)


def _labels(keyboard) -> list[str]:
    return [button.text for row in keyboard.keyboard for button in row]


def test_main_keyboard_is_persistent_and_has_send_button() -> None:
    keyboard = main_reply_keyboard()

    assert keyboard.is_persistent is True
    assert keyboard.resize_keyboard is True
    assert BTN_SEND_TRACK in _labels(keyboard)
    assert BTN_SOUNDCLOUD in _labels(keyboard)
    assert BTN_AUDIO_TOOLS in _labels(keyboard)


def test_editor_keyboard_has_finish_and_cancel() -> None:
    labels = _labels(editor_reply_keyboard())

    assert BTN_FINISH in labels
    assert BTN_CANCEL in labels


def test_soundcloud_file_has_single_edit_button() -> None:
    keyboard = soundcloud_edit_keyboard("abc123")

    assert len(keyboard.inline_keyboard) == 1
    assert keyboard.inline_keyboard[0][0].callback_data == "soundcloud:edit:abc123"


def test_tools_submenu_has_both_media_actions() -> None:
    labels = _labels(tools_reply_keyboard())

    assert BTN_EXTRACT_AUDIO in labels
    assert BTN_CONVERT_FORMAT in labels
