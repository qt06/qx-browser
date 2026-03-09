import wx
import wx.html2 as wv
import os
import sys
import json

def resource_path(relative_path):
    """ 获取资源文件的绝对路径 """
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, 'userdata', relative_path)
    else:
        return os.path.join(os.path.abspath("."), 'userdata', relative_path)

def load_config():
    """加载配置文件"""
    config_path = resource_path("config.json")
    default_config = {
        "window_title": "晴轩浏览器",
        "default_url": "about:blank",
        "js_file": "content_script.js",
        "show_address_bar": True,
        "window_size": {
            "width": 1200,
            "height": 800
        }
    }
    
    try:
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
                default_config.update(user_config)
                print(f"配置文件加载成功: {config_path}")
        else:
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, indent=4, ensure_ascii=False)
            print(f"已创建默认配置文件: {config_path}")
    except Exception as e:
        print(f"加载配置文件失败，使用默认配置: {e}")
    
    return default_config


class CustomAccessible(wx.Accessible):

	def __init__(self, accname, win = None):
		super().__init__(win)
		self._custom_name = accname

	def GetName(self, childId):
		return (wx.ACC_OK, self._custom_name)

class QXBrowserFrame(wx.Frame):
    def __init__(self, config):
        self.config = config
        window_size = config.get("window_size", {"width": 1200, "height": 800})
        
        super().__init__(
            None, 
            title=config.get("window_title", "晴轩浏览器"),
            size=(window_size.get("width", 1200), window_size.get("height", 800))
        )
        
        self.panel = wx.Panel(self)
        self.main_sizer = wx.BoxSizer(wx.VERTICAL)
        
        if config.get("show_address_bar", True):
            self.setup_address_bar()
        
        self.webview = wv.WebView.New(self.panel, backend=wv.WebViewBackendEdge)
        self.webview.Bind(wv.EVT_WEBVIEW_LOADED, self.on_page_loaded)
        self.webview.Bind(wv.EVT_WEBVIEW_TITLE_CHANGED, self.on_title_changed)
        self.webview.Bind(wv.EVT_WEBVIEW_ERROR, self.on_page_error)
        self.webview.Bind(wv.EVT_WEBVIEW_NAVIGATING, self.on_navigating)
        self.webview.Bind(wv.EVT_WEBVIEW_NAVIGATED, self.on_navigated)
        
        self.main_sizer.Add(self.webview, 1, wx.EXPAND | wx.ALL, 5)
        
        self.panel.SetSizer(self.main_sizer)
        
        # 设置默认 JS 文件路径
        default_js = config.get("js_file", "content_script.js")
        self.default_js_path = resource_path(default_js)
        
        default_url = config.get("default_url", "about:blank")
        if default_url and default_url != "about:blank":
            self.load_url(default_url)
        
        self.Center()
        self.Show()
    
    def setup_address_bar(self):
        """设置地址栏"""
        self.control_sizer = wx.BoxSizer(wx.HORIZONTAL)
        
        # 导航按钮（使用文本而非图标）
        self.back_btn = wx.Button(self.panel, label="后退", size=(50, -1))
        self.forward_btn = wx.Button(self.panel, label="前进", size=(50, -1))
        self.refresh_btn = wx.Button(self.panel, label="刷新", size=(50, -1))
        
        self.back_btn.Bind(wx.EVT_BUTTON, self.on_go_back)
        self.forward_btn.Bind(wx.EVT_BUTTON, self.on_go_forward)
        self.refresh_btn.Bind(wx.EVT_BUTTON, self.on_refresh)
        
        self.back_btn.Enable(False)
        self.forward_btn.Enable(False)
        
        # URL 输入框
        self.url_input = wx.TextCtrl(
            self.panel, 
            value='about:blank', 
            size=(500, -1),
            style=wx.TE_PROCESS_ENTER
        )
        self.url_input.Bind(wx.EVT_TEXT_ENTER, self.on_open_url)
        self.url_input.SetAccessible(CustomAccessible('地址'))
        # 状态显示
        self.status_text = wx.StaticText(self.panel, label="就绪")
        
        # 添加控件到布局
        self.control_sizer.Add(self.back_btn, 0, wx.ALL | wx.CENTER, 2)
        self.control_sizer.Add(self.forward_btn, 0, wx.ALL | wx.CENTER, 2)
        self.control_sizer.Add(self.refresh_btn, 0, wx.ALL | wx.CENTER, 2)
        self.control_sizer.Add(self.url_input, 1, wx.ALL | wx.EXPAND, 5)
        self.control_sizer.Add(self.status_text, 0, wx.ALL | wx.CENTER, 5)
        
        self.main_sizer.Add(self.control_sizer, 0, wx.EXPAND)
    
    def update_navigation_buttons(self):
        """更新前进/后退按钮状态"""
        if hasattr(self, 'back_btn') and hasattr(self, 'forward_btn'):
            self.back_btn.Enable(self.webview.CanGoBack())
            self.forward_btn.Enable(self.webview.CanGoForward())
    
    def on_go_back(self, event):
        """后退"""
        if self.webview.CanGoBack():
            self.webview.GoBack()
    
    def on_go_forward(self, event):
        """前进"""
        if self.webview.CanGoForward():
            self.webview.GoForward()
    
    def on_refresh(self, event):
        """刷新页面"""
        self.webview.Reload()
    
    def get_js_for_domain(self, url):
        """根据域名获取对应的 JS 文件"""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc
            
            # 移除端口号的域名
            if ':' in domain:
                domain = domain.split(':')[0]
            
            if not domain:
                return None
            
            # 构造域名特定的 JS 文件名
            domain_js_file = f"{domain}.user.js"
            domain_js_path = resource_path(domain_js_file)
            
            # 优先检查域名特定的 JS 文件
            if os.path.exists(domain_js_path):
                print(f"找到域名特定 JS 文件: {domain_js_file}")
                with open(domain_js_path, 'r', encoding='utf-8') as f:
                    return f.read()
            
            # 回退到默认 JS 文件
            if os.path.exists(self.default_js_path):
                print(f"使用默认 JS 文件")
                with open(self.default_js_path, 'r', encoding='utf-8') as f:
                    return f.read()
            
            return None
            
        except Exception as e:
            print(f"获取 JS 文件失败: {e}")
            return None
    
    def on_open_url(self, event):
        """打开网址"""
        url = self.url_input.GetValue().strip()
        if not url:
            wx.MessageBox("请输入网址", "提示", wx.OK | wx.ICON_INFORMATION)
            return
        
        if not url.startswith(('http://', 'https://', 'file://', 'about:')):
            url = 'https://' + url
            self.url_input.SetValue(url)
        
        self.load_url(url)
    
    def load_url(self, url):
        if hasattr(self, 'status_text'):
            self.status_text.SetLabel("加载中...")
        self.webview.LoadURL(url)
    
    def on_navigating(self, event):
        if hasattr(self, 'status_text'):
            self.status_text.SetLabel("加载中...")
    
    def on_navigated(self, event):
        """导航完成时更新按钮状态"""
        wx.CallAfter(self.update_navigation_buttons)
    
    def on_page_loaded(self, event):
        """页面加载完成"""
        url = self.webview.GetCurrentURL()
        
        if hasattr(self, 'status_text'):
            self.status_text.SetLabel("就绪")
        
        if hasattr(self, 'url_input'):
            self.url_input.SetValue(url)
        
        print(f"页面加载完成: {url}")
        
        self.update_navigation_buttons()
        
        if url != 'about:blank':
            wx.CallLater(500, self.inject_local_js)
    
    def inject_local_js(self):
        """注入本地 JavaScript"""
        url = self.webview.GetCurrentURL()
        js_content = self.get_js_for_domain(url)
        
        if not js_content:
            print("没有可注入的 JS 内容")
            return
        
        import json
        js_content_json = json.dumps(js_content)
        
        inject_script = f"""
(function() {{
    try {{
        const script = document.createElement('script');
        script.textContent = {js_content_json};
        (document.head || document.documentElement).appendChild(script);
        console.log('[Injector] JS 注入成功');
    }} catch(e) {{
        console.error('[Injector] 注入失败:', e);
    }}
}})();
"""
        
        try:
            self.webview.RunScript(inject_script)
            print("JS 注入请求已发送")
        except Exception as e:
            print(f"JS 注入失败: {e}")

    def on_title_changed(self, event):
        title = event.GetString()
        base_title = self.config.get("window_title", "晴轩浏览器")
        if title:
            self.SetTitle(f"{title} - {base_title}")
        else:
            self.SetTitle(base_title)
    
    def on_page_error(self, event):
        error_msg = f"加载错误: {event.GetString()}"
        if hasattr(self, 'status_text'):
            self.status_text.SetLabel("错误")
        wx.MessageBox(error_msg, "错误", wx.OK | wx.ICON_ERROR)


class QXBrowserApp(wx.App):
    def OnInit(self):
        if not wv.WebView.IsBackendAvailable(wv.WebViewBackendEdge):
            wx.MessageBox(
                "Edge WebView2 运行时未安装!\n\n"
                "请从以下地址下载:\n"
                "https://developer.microsoft.com/en-us/microsoft-edge/webview2/ ",
                "缺少 WebView2 运行时",
                wx.OK | wx.ICON_ERROR
            )
            return False
        
        self.config = load_config()
        self.frame = QXBrowserFrame(self.config)
        return True


if __name__ == "__main__":
    app = QXBrowserApp(False)
    app.MainLoop()