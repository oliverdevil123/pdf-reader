import os
import fitz  # PyMuPDF
from kivy.lang import Builder
from kivy.core.window import Window
from kivy.uix.scrollview import ScrollView
from kivy.uix.image import Image
from kivy.properties import StringProperty, BooleanProperty, ListProperty, NumericProperty
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.graphics.texture import Texture

from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFloatingActionButton
from kivymd.uix.filemanager import MDFileManager
from kivymd.uix.dialog import MDDialog
from kivymd.uix.list import OneLineListItem
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.toolbar import MDTopAppBar
from kivymd.uix.label import MDLabel
from kivymd.uix.slider import MDSlider
from kivymd.icon_definitions import md_icons
from kivy.utils import platform

class ZoomableScrollView(ScrollView):
    """ScrollView với khả năng thu phóng"""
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
        self.scale = 1.0
        self.apply_zoom()

    def apply_zoom(self):
        if hasattr(self, 'content') and self.content:
            # Lấy hình PDF trong content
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
    file_content = StringProperty("Chào mừng đến với PDF Reader!\n\nChọn một file PDF để bắt đầu đọc.")
    is_dark_theme = BooleanProperty(False)
    zoom_level = StringProperty("100%")
    recent_files = ListProperty([])
    current_page = NumericProperty(0)
    total_pages = NumericProperty(0)
    pdf_document = None
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        Window.bind(on_keyboard=self.events)
        self.manager_open = False
        self.file_manager = MDFileManager(
            exit_manager=self.exit_manager, select_path=self.select_path
        )
    def build(self):
        self.theme_cls.theme_style = "Light"
        self.theme_cls.primary_palette = "Blue"
        self.title = "PDF Reader"
        

        # Tải danh sách file gần đây
        self.load_recent_files()
        
        return Builder.load_string(KV_STRING)

    def on_start(self):
        self.root.ids.scroll_view.content = self.root.ids.pdf_image
        # Tạo menu dropdown
        self.update_menu()

    def update_menu(self):
        menu_items = [
            {
                "text": "Mở file PDF",
                "viewclass": "OneLineListItem",
                "on_release": lambda x="open": self.open_file_manager(),
            },
            {
                "text": "Thu phóng +",
                "viewclass": "OneLineListItem", 
                "on_release": lambda x="zoom_in": self.zoom_in(),
            },
            {
                "text": "Thu phóng -",
                "viewclass": "OneLineListItem",
                "on_release": lambda x="zoom_out": self.zoom_out(),
            },
            {
                "text": "Reset zoom",
                "viewclass": "OneLineListItem",
                "on_release": lambda x="reset_zoom": self.reset_zoom(),
            },
            {
                "text": "Đổi theme",
                "viewclass": "OneLineListItem",
                "on_release": lambda x="toggle_theme": self.toggle_theme(),
            },
        ]
        
        # Thêm file gần đây vào menu
        if self.recent_files:
            menu_items.append({
                "text": "--- File gần đây ---",
                "viewclass": "OneLineListItem",
                "on_release": None,
            })
            for file_path in self.recent_files[:5]:  # Hiển thị tối đa 5 file
                file_name = os.path.basename(file_path)
                menu_items.append({
                    "text": f"• {file_name}",
                    "viewclass": "OneLineListItem",
                    "on_release": lambda x=file_path: self.load_pdf_file(x),
                })
        
        self.menu = MDDropdownMenu(
            items=menu_items,
            width_mult=4,
        )

    def open_file_manager(self):
        # Mở file manager ở thư mục Documents hoặc home
        if platform == "android":
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.READ_EXTERNAL_STORAGE])
            
        self.file_manager.show(os.path.expanduser("~"))  # output manager to the screen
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
            # Đóng file PDF hiện tại nếu có
            if self.pdf_document:
                self.pdf_document.close()
            
            # Mở file PDF mới
            self.pdf_document = fitz.open(file_path)
            self.total_pages = len(self.pdf_document)
            self.current_page = 1  # Bắt đầu từ trang 1
            
            # Hiển thị trang đầu tiên
            self.show_page()
            
            self.current_file = os.path.basename(file_path)
            self.root.ids.toolbar.title = f"PDF Reader - {self.current_file}"
            self.root.ids.page_info.text = f"Trang {self.current_page}/{self.total_pages}"
            
        except Exception as e:
            self.show_error_dialog(f"Lỗi khi đọc file PDF: {str(e)}")

    def show_page(self):
        if not self.pdf_document or self.current_page < 1 or self.current_page > self.total_pages:
            return

        try:
            page = self.pdf_document[self.current_page - 1]

            # rotation metadata của PDF
            rotate = page.rotation  
            mat = fitz.Matrix(2.0, 2.0).prerotate(rotate)  # ✅ dùng prerotate (chữ thường)

            pix = page.get_pixmap(matrix=mat)

            texture = Texture.create(size=(pix.width, pix.height), colorfmt="rgb")
            texture.blit_buffer(pix.samples, colorfmt="rgb", bufferfmt="ubyte")

            # 🔄 Lật lại theo trục Y để PDF không bị ngược
            texture.flip_vertical()

            self.root.ids.pdf_image.texture = texture
            self.root.ids.pdf_image.size = (
                pix.width * self.root.ids.scroll_view.scale,
                pix.height * self.root.ids.scroll_view.scale
            )
            self.root.ids.pdf_image.size_hint = (None, None)

        except Exception as e:
            self.show_error_dialog(f"Lỗi khi hiển thị trang: {str(e)}")



    def next_page(self):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.show_page()
            self.root.ids.page_info.text = f"Trang {self.current_page}/{self.total_pages}"
            self.root.ids.page_slider.value = self.current_page

    def prev_page(self):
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

    def zoom_in(self):
        scroll_view = self.root.ids.scroll_view
        scroll_view.zoom_in()
        self.update_zoom_display()

    def zoom_out(self):
        scroll_view = self.root.ids.scroll_view
        scroll_view.zoom_out()
        self.update_zoom_display()

    def reset_zoom(self):
        scroll_view = self.root.ids.scroll_view
        scroll_view.reset_zoom()
        self.update_zoom_display()

    def update_zoom_display(self):
        scroll_view = self.root.ids.scroll_view
        zoom_percent = int(scroll_view.scale * 100)
        self.zoom_level = f"{zoom_percent}%"
        self.root.ids.zoom_label.text = self.zoom_level

    def toggle_theme(self):
        self.is_dark_theme = not self.is_dark_theme
        self.theme_cls.theme_style = "Dark" if self.is_dark_theme else "Light"

    def show_error_dialog(self, message):
        self.dialog = MDDialog(
            title="Lỗi",
            text=message,
            size_hint=(0.8, 0.3)
        )
        self.dialog.open()

    def show_menu(self, button):
        # Cập nhật menu với file gần đây mới nhất
        self.update_menu()
        self.menu.caller = button
        self.menu.open()
        
    def add_to_recent_files(self, file_path):
        """Thêm file vào danh sách file gần đây"""
        if file_path in self.recent_files:
            self.recent_files.remove(file_path)
        self.recent_files.insert(0, file_path)
        
        # Giới hạn số lượng file gần đây
        if len(self.recent_files) > 10:
            self.recent_files = self.recent_files[:10]
            
        # Lưu danh sách file gần đây
        self.save_recent_files()
        
    def load_recent_files(self):
        """Tải danh sách file gần đây từ file"""
        try:
            config_dir = self.user_data_dir
            if not os.path.exists(config_dir):
                os.makedirs(config_dir)
                
            recent_files_path = os.path.join(config_dir, "recent_files.txt")
            if os.path.exists(recent_files_path):
                with open(recent_files_path, 'r', encoding='utf-8') as f:
                    files = f.read().splitlines()
                    # Chỉ giữ lại các file tồn tại
                    self.recent_files = [f for f in files if os.path.exists(f)]
        except:
            self.recent_files = []
            
    def save_recent_files(self):
        """Lưu danh sách file gần đây vào file"""
        try:
            config_dir = self.user_data_dir
            if not os.path.exists(config_dir):
                os.makedirs(config_dir)
                
            recent_files_path = os.path.join(config_dir, "recent_files.txt")
            with open(recent_files_path, 'w', encoding='utf-8') as f:
                for file_path in self.recent_files:
                    f.write(file_path + '\n')
        except:
            pass

KV_STRING = '''
#:import rgba kivy.utils.get_color_from_hex

<ZoomableScrollView>:
    do_scroll_x: True
    do_scroll_y: True
    bar_width: "8dp"
    bar_color: rgba("#1976D2")
    bar_inactive_color: rgba("#BBDEFB")

<PDFPageImage>:
    allow_stretch: True
    keep_ratio: True

MDScreen:
    md_bg_color: app.theme_cls.bg_normal
    
    MDBoxLayout:
        orientation: "vertical"
        spacing: "10dp"
        padding: "10dp"

        MDTopAppBar:
            id: toolbar
            title: "PDF Reader"
            elevation: 4
            left_action_items: [["menu", lambda x: app.show_menu(x)]]
            right_action_items: [["magnify", lambda x: app.zoom_in()], ["magnify-minus", lambda x: app.zoom_out()]]
            md_bg_color: rgba("#2196F3")
            specific_text_color: rgba("#FFFFFF")

        MDBoxLayout:
            orientation: "horizontal"
            size_hint_y: None
            height: "40dp"
            padding: "10dp", 0
            spacing: "10dp"

            MDLabel:
                text: "File:"
                size_hint_x: None
                width: "40dp"
                bold: True

            MDLabel:
                text: app.current_file if app.current_file else "Chưa chọn file"
                halign: "left"
                text_color: rgba("#666666")
                size_hint_x: 0.4

            Widget:
                size_hint_x: None
                width: "20dp"

            MDLabel:
                text: "Zoom:"
                size_hint_x: None
                width: "50dp"
                bold: True

            MDLabel:
                id: zoom_label
                text: app.zoom_level
                size_hint_x: None
                width: "60dp"
                halign: "center"
                text_color: rgba("#1976D2")
                bold: True

        MDBoxLayout:
            orientation: "horizontal"
            size_hint_y: None
            height: "40dp"
            padding: "10dp", 0
            spacing: "10dp"

            MDFloatingActionButton:
                icon: "chevron-left"
                on_release: app.prev_page()
                size_hint_x: None
                width: "40dp"
                elevation: 2
                md_bg_color: rgba("#2196F3")

            MDSlider:
                id: page_slider
                min: 1
                max: app.total_pages if app.total_pages > 0 else 1
                value: app.current_page
                on_value: app.go_to_page(self, self.value)
                size_hint_x: 0.6

            MDLabel:
                id: page_info
                text: "Trang 0/0"
                size_hint_x: None
                width: "100dp"
                halign: "center"
                bold: True

            MDFloatingActionButton:
                icon: "chevron-right"
                on_release: app.next_page()
                size_hint_x: None
                width: "40dp"
                elevation: 2
                md_bg_color: rgba("#2196F3")

        ZoomableScrollView:
            id: scroll_view
            size_hint_y: 1
            bar_width: 10

            PDFPageImage:
                id: pdf_image
                size_hint: None, None
                allow_stretch: True

        MDBoxLayout:
            orientation: "horizontal"
            size_hint_y: None
            height: "60dp"
            padding: "10dp"
            spacing: "10dp"

            MDFloatingActionButton:
                icon: "folder-open"
                on_release: app.open_file_manager()
                elevation: 4
                md_bg_color: rgba("#2196F3")

            MDFloatingActionButton:
                icon: "plus"
                on_release: app.zoom_in()
                elevation: 4
                md_bg_color: rgba("#FF9800")

            MDFloatingActionButton:
                icon: "minus"
                on_release: app.zoom_out()
                elevation: 4
                md_bg_color: rgba("#FF9800")

            MDFloatingActionButton:
                icon: "autorenew"
                on_release: app.reset_zoom()
                elevation: 4
                md_bg_color: rgba("#4CAF50")

            MDFloatingActionButton:
                icon: "theme-light-dark"
                on_release: app.toggle_theme()
                elevation: 4
                md_bg_color: rgba("#9C27B0")
'''

if __name__ == '__main__':
    PDFReaderApp().run()

