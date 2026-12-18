from app.markdown_filter import (
    MarkdownImageFilter,
    _is_direct_image_url,
    sanitize_markdown_images,
)


def test_direct_image_url_detection():
    assert _is_direct_image_url("https://example.com/a.jpg")
    assert _is_direct_image_url("https://example.com/a.png?imageView2/1")
    assert _is_direct_image_url("data:image/png;base64,AAAA")
    assert _is_direct_image_url("/uploads/a.webp")
    assert not _is_direct_image_url("https://example.com/recipe/123")
    assert not _is_direct_image_url("")


def test_streaming_filter_keeps_direct_image_and_fixes_page_link():
    f = MarkdownImageFilter()
    out = f.feed("前文 ![菜")
    out += f.feed("名](https://example.com/a.jpg) 后文 ![页](https://example.com/page)")
    out += f.flush()

    assert "![菜名](https://example.com/a.jpg)" in out
    assert "![页](https://example.com/page)" not in out
    assert "[页](https://example.com/page)" in out


def test_streaming_filter_handles_exclamation_split_across_chunks():
    f = MarkdownImageFilter()
    out = f.feed("hello !") + f.feed("[alt](https://example.com/a.png)") + f.flush()
    assert "![alt](https://example.com/a.png)" in out


def test_sanitize_markdown_images_for_history():
    text = "![ok](https://example.com/a.png) ![bad](https://example.com/page)"
    result = sanitize_markdown_images(text)
    assert "![ok](https://example.com/a.png)" in result
    assert "![bad](https://example.com/page)" not in result
    assert "[bad](https://example.com/page)" in result
