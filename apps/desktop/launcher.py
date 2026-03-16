"""
BidMaster AI - 独立应用启动器
将后端服务和前端静态文件打包为单一exe
"""

import os
import sys
import subprocess
import threading
import time
import socket
from pathlib import Path

# 获取资源路径（PyInstaller打包时使用）
def resource_path(relative_path):
    """获取资源文件的绝对路径"""
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller 打包后的路径
        base_path = sys._MEIPASS
    else:
        # 开发环境路径
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


class BidMasterLauncher:
    """BidMaster 应用启动器"""
    
    def __init__(self):
        self.port = 8000
        self.frontend_port = 3000
        self.processes = []
        self.base_dir = resource_path('')
        
    def find_free_port(self, start_port=8000):
        """查找可用端口"""
        for port in range(start_port, start_port + 100):
            if self.is_port_available(port):
                return port
        return start_port
    
    def is_port_available(self, port):
        """检查端口是否可用"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('127.0.0.1', port))
                return True
        except OSError:
            return False
    
    def wait_for_port(self, port, timeout=30):
        """等待端口可用"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(1)
                    s.connect(('127.0.0.1', port))
                    return True
            except (socket.timeout, ConnectionRefusedError):
                time.sleep(0.5)
        return False
    
    def start_backend(self):
        """启动后端服务"""
        print("正在启动后端服务...")
        
        # 检查数据库
        db_path = os.path.join(self.base_dir, 'data', 'bidmaster.db')
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # 检查环境变量
        env = os.environ.copy()
        
        # 尝试使用SQLite作为默认数据库
        db_url = f'sqlite:///{db_path}'
        
        backend_env = env.copy()
        backend_env['DATABASE_URL'] = db_url
        backend_env['PYTHONPATH'] = self.base_dir
        
        # 查找或创建虚拟环境
        venv_python = self.find_venv_python()
        
        backend_path = os.path.join(self.base_dir, 'apps', 'api')
        
        try:
            # 尝试直接运行
            cmd = [sys.executable, '-m', 'uvicorn', 'app.main:app', 
                   '--host', '127.0.0.1', '--port', str(self.port)]
            
            proc = subprocess.Popen(
                cmd,
                cwd=backend_path,
                env=backend_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            self.processes.append(('backend', proc))
            
            # 等待后端启动
            if self.wait_for_port(self.port, timeout=15):
                print(f"后端服务已启动: http://127.0.0.1:{self.port}")
                return True
            else:
                print("后端服务启动失败")
                return False
                
        except Exception as e:
            print(f"启动后端失败: {e}")
            return False
    
    def start_frontend(self):
        """启动前端服务"""
        print("正在启动前端服务...")
        
        # 检查前端静态文件
        frontend_build = os.path.join(self.base_dir, 'apps', 'web', 'out')
        
        if not os.path.exists(frontend_build):
            print("前端静态文件不存在，请先构建前端")
            # 尝试启动简单HTTP服务器
            return self.start_simple_server()
        
        try:
            # 使用Python内置HTTP服务器
            cmd = [sys.executable, '-m', 'http.server', str(self.frontend_port),
                   '--directory', frontend_build]
            
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            self.processes.append(('frontend', proc))
            
            if self.wait_for_port(self.frontend_port, timeout=5):
                print(f"前端服务已启动: http://127.0.0.1:{self.frontend_port}")
                return True
            
        except Exception as e:
            print(f"启动前端失败: {e}")
        
        return False
    
    def start_simple_server(self):
        """启动简单HTTP服务器"""
        print("启动简单文件服务器...")
        
        # 使用简单的HTTP服务器
        import http.server
        import socketserver
        
        frontend_build = os.path.join(self.base_dir, 'apps', 'web', 'out')
        
        if not os.path.exists(frontend_build):
            frontend_build = os.path.join(os.path.dirname(self.base_dir), 'apps', 'web', 'out')
        
        if not os.path.exists(frontend_build):
            print("未找到前端文件，请先运行 npm run build")
            return False
        
        os.chdir(frontend_build)
        
        with socketserver.TCPServer(("", self.frontend_port), http.server.SimpleHTTPRequestHandler) as httpd:
            print(f"前端服务已启动: http://127.0.0.1:{self.frontend_port}")
            httpd.serve_forever()
    
    def find_venv_python(self):
        """查找虚拟环境Python"""
        # 检查常见虚拟环境路径
        venv_paths = [
            os.path.join(self.base_dir, 'venv', 'Scripts', 'python.exe'),
            os.path.join(self.base_dir, 'venv', 'bin', 'python'),
            os.path.join(os.path.dirname(self.base_dir), 'venv', 'Scripts', 'python.exe'),
            os.path.join(os.path.dirname(self.base_dir), 'venv', 'bin', 'python'),
        ]
        
        for path in venv_paths:
            if os.path.exists(path):
                return path
        
        return sys.executable
    
    def open_browser(self):
        """打开浏览器"""
        import webbrowser
        url = f'http://127.0.0.1:{self.frontend_port}'
        time.sleep(1)
        webbrowser.open(url)
    
    def run(self):
        """运行应用"""
        print("=" * 50)
        print("BidMaster AI - 投标文件辅助编写工具")
        print("=" * 50)
        
        # 查找可用端口
        self.port = self.find_free_port(8000)
        self.frontend_port = self.find_free_port(3000)
        
        # 启动后端
        if not self.start_backend():
            print("应用启动失败")
            self.cleanup()
            return
        
        # 启动前端
        self.start_frontend()
        
        # 打开浏览器
        self.open_browser()
        
        print("\n应用已启动!")
        print(f"后端: http://127.0.0.1:{self.port}")
        print(f"前端: http://127.0.0.1:{self.frontend_port}")
        print("\n按 Ctrl+C 停止应用")
        
        try:
            # 保持运行
            while True:
                time.sleep(1)
                # 检查进程状态
                for name, proc in self.processes:
                    if proc.poll() is not None:
                        print(f"{name} 进程已退出")
        except KeyboardInterrupt:
            print("\n正在停止应用...")
            self.cleanup()
    
    def cleanup(self):
        """清理进程"""
        for name, proc in self.processes:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except:
                try:
                    proc.kill()
                except:
                    pass


def main():
    """主函数"""
    launcher = BidMasterLauncher()
    launcher.run()


if __name__ == '__main__':
    main()
