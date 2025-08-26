import os
import fitz  # PyMuPDF
from kivy.lang import Builder
from kivy.core.window import Window
from kivy.uix.scrollview import ScrollView
from kivy.uix.image import Image
from kivy.properties import StringProperty, BooleanProperty, ListProperty, NumericProperty
from kivy.graphics.texture import Texture
from kivy.utils import platform

from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFloatingActionButton
from kivymd.uix.filemanager import MDFileManager
from kivymd.uix.dialog import MDDialog
from kivy.core.window import Window
Window.size = (400, 620)


class ZoomableScrollView(ScrollView):
    """ScrollView với khả năng thu phóng"""
    from kivy.properties import NumericProperty
    scale = NumericProperty(1.0)
    min_scale = 0.5
    max_scale = 3.0
    scale_step = 0.1

    def on_touch_down(self, touch):
        if touch.is_mouse_scrolling:
            if touch.button == 'scrolldown':
                self.zoom_in()
            elif touch.button == 'scrollup':
                self.zoom_out()
            return True
        return super().on_touch_down(touch)

    def zoom_in(self):
        if self.scale < self.max_scale:
            self.scale += self.scale_step
            self.apply_zoom()

    def zoom_out(self):
        if self.scale > self.min_scale:
            self.scale -= self.scale_step
            self.apply_zoom()

    def reset_zoom(self):
        self.scale = 0.7
        self.apply_zoom()

    def apply_zoom(self):
        if hasattr(self, 'content') and self.content:
            pdf_image = self.content
            if pdf_image.texture:
                pdf_image.size = (pdf_image.texture.width * self.scale,
                                  pdf_image.texture.height * self.scale)
                pdf_image.size_hint = (None, None)


class PDFPageImage(Image):
    """Widget hiển thị trang PDF dưới dạng hình ảnh"""
    pass


class PDFReaderApp(MDApp):
    current_file = StringProperty("")
    is_dark_theme = BooleanProperty(False)
    zoom_level = StringProperty("100%")
    recent_files = ListProperty([])
    current_page = NumericProperty(0)
    total_pages = NumericProperty(0)
    pdf_document = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.manager_open = False
        self.file_manager = MDFileManager(
            exit_manager=self.exit_manager, select_path=self.select_path
        )

    def build(self):
        self.theme_cls.theme_style = "Light"
        self.theme_cls.primary_palette = "Blue"
        self.title = "PDF Reader"
        self.load_recent_files()
        return Builder.load_file("test.kv")

    def on_start(self):
        self.root.ids.scroll_view.content = self.root.ids.pdf_image

    def open_file_manager(self, *args):
        if platform == "android":
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.READ_EXTERNAL_STORAGE])
        self.file_manager.show(os.path.expanduser("~"))
        self.manager_open = True

    def select_path(self, path):
        self.exit_manager()
        if path.endswith('.pdf'):
            self.load_pdf_file(path)
            self.add_to_recent_files(path)
        else:
            self.show_error_dialog("Vui lòng chọn file PDF (.pdf)")

    def exit_manager(self, *args):
        self.file_manager.close()

    def load_pdf_file(self, file_path):
        try:
            if self.pdf_document:
                self.pdf_document.close()

            self.pdf_document = fitz.open(file_path)
            self.total_pages = len(self.pdf_document)
            self.current_page = 1
            self.show_page()

            self.current_file = os.path.basename(file_path)
            self.root.ids.page_info.text = f"Trang {self.current_page}/{self.total_pages}"

        except Exception as e:
            self.show_error_dialog(f"Lỗi khi đọc file PDF: {str(e)}")

    def show_page(self):
        if not self.pdf_document or not (1 <= self.current_page <= self.total_pages):
            return
        try:
            page = self.pdf_document[self.current_page - 1]
            mat = fitz.Matrix(2.0, 2.0).prerotate(page.rotation)
            pix = page.get_pixmap(matrix=mat)

            texture = Texture.create(size=(pix.width, pix.height), colorfmt="rgb")
            texture.blit_buffer(pix.samples, colorfmt="rgb", bufferfmt="ubyte")
            texture.flip_vertical()

            self.root.ids.pdf_image.texture = texture
            self.root.ids.pdf_image.size = (
                pix.width * self.root.ids.scroll_view.scale,
                pix.height * self.root.ids.scroll_view.scale
            )
            self.root.ids.pdf_image.size_hint = (None, None)
        except Exception as e:
            self.show_error_dialog(f"Lỗi khi hiển thị trang: {str(e)}")

    def next_page(self, *args):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.show_page()
            self.root.ids.page_info.text = f"Trang {self.current_page}/{self.total_pages}"
            self.root.ids.page_slider.value = self.current_page

    def prev_page(self, *args):
        if self.current_page > 1:
            self.current_page -= 1
            self.show_page()
            self.root.ids.page_info.text = f"Trang {self.current_page}/{self.total_pages}"
            self.root.ids.page_slider.value = self.current_page

    def go_to_page(self, instance, value):
        if self.pdf_document and 1 <= value <= self.total_pages:
            self.current_page = int(value)
            self.show_page()
            self.root.ids.page_info.text = f"Trang {self.current_page}/{self.total_pages}"

    def zoom_in(self, *args):
        self.root.ids.scroll_view.zoom_in()
        self.update_zoom_display()

    def zoom_out(self, *args):
        self.root.ids.scroll_view.zoom_out()
        self.update_zoom_display()

    def reset_zoom(self, *args):
        self.root.ids.scroll_view.reset_zoom()
        self.update_zoom_display()

    def update_zoom_display(self):
        zoom_percent = int(self.root.ids.scroll_view.scale * 100)
        self.zoom_level = f"{zoom_percent}%"
        self.root.ids.zoom_label.text = self.zoom_level

    def toggle_theme(self, *args):
        self.is_dark_theme = not self.is_dark_theme
        self.theme_cls.theme_style = "Dark" if self.is_dark_theme else "Light"

    def show_error_dialog(self, message):
        self.dialog = MDDialog(title="Lỗi", text=message, size_hint=(0.8, 0.3))
        self.dialog.open()

    def add_to_recent_files(self, file_path):
        if file_path in self.recent_files:
            self.recent_files.remove(file_path)
        self.recent_files.insert(0, file_path)
        if len(self.recent_files) > 10:
            self.recent_files = self.recent_files[:10]
        self.save_recent_files()

    def load_recent_files(self):
        try:
            config_dir = self.user_data_dir
            os.makedirs(config_dir, exist_ok=True)
            recent_files_path = os.path.join(config_dir, "recent_files.txt")
            if os.path.exists(recent_files_path):
                with open(recent_files_path, 'r', encoding='utf-8') as f:
                    files = f.read().splitlines()
                    self.recent_files = [f for f in files if os.path.exists(f)]
        except:
            self.recent_files = []

    def save_recent_files(self):
        try:
            config_dir = self.user_data_dir
            os.makedirs(config_dir, exist_ok=True)
            recent_files_path = os.path.join(config_dir, "recent_files.txt")
            with open(recent_files_path, 'w', encoding='utf-8') as f:
                for file_path in self.recent_files:
                    f.write(file_path + '\n')
        except:
            pass

if __name__ == "__main__":
    PDFReaderApp().run()
