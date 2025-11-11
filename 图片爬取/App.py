import os
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import re
import hashlib
from PIL import Image
import io

class StaticImageScraper:
    def __init__(self, output_dir="downloaded_images"):
        self.output_dir = output_dir
        self.session = requests.Session()
        self.setup_session()
        self.create_output_dir()
    
    def setup_session(self):
        """设置请求会话"""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
        self.session.headers.update(headers)
    
    def create_output_dir(self):
        """创建输出目录"""
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            print(f"创建目录: {self.output_dir}")
    
    def sanitize_filename(self, filename):
        """清理文件名，移除非法字符"""
        # 移除URL查询参数
        filename = re.sub(r'\?.*$', '', filename)
        
        # 替换非法文件名字符
        illegal_chars = r'[<>:"/\\|?*]'
        filename = re.sub(illegal_chars, '_', filename)
        
        # 移除首尾空格和点
        filename = filename.strip().strip('.')
        
        # 限制文件名长度
        if len(filename) > 200:
            name, ext = os.path.splitext(filename)
            filename = name[:200-len(ext)] + ext
        
        return filename
    
    def get_file_extension(self, url, content_type=None):
        """根据URL和Content-Type确定文件扩展名"""
        # 优先从URL中获取扩展名
        parsed_url = urlparse(url)
        path = parsed_url.path.lower()
        
        # 常见图片扩展名
        image_extensions = {
            '.jpg': '.jpg', '.jpeg': '.jpg', 
            '.png': '.png',
            '.gif': '.gif',
            '.webp': '.webp',
            '.bmp': '.bmp',
            '.svg': '.svg',
            '.ico': '.ico',
            '.tiff': '.tiff', '.tif': '.tiff'
        }
        
        # 检查URL中的扩展名
        for ext in image_extensions:
            if path.endswith(ext):
                return image_extensions[ext]
        
        # 根据Content-Type判断
        if content_type:
            content_type = content_type.lower()
            if 'jpeg' in content_type or 'jpg' in content_type:
                return '.jpg'
            elif 'png' in content_type:
                return '.png'
            elif 'gif' in content_type:
                return '.gif'
            elif 'webp' in content_type:
                return '.webp'
            elif 'svg' in content_type:
                return '.svg'
        
        # 默认扩展名
        return '.jpg'
    
    def download_image(self, img_url, referer=None):
        """下载单个图片"""
        try:
            # 设置Referer头
            headers = {'Referer': referer} if referer else {}
            
            print(f"正在下载: {img_url}")
            response = self.session.get(img_url, headers=headers, timeout=15, stream=True)
            response.raise_for_status()
            
            # 获取内容类型
            content_type = response.headers.get('content-type', '')
            
            # 检查是否为图片
            if not any(img_type in content_type for img_type in ['image', 'octet-stream']):
                print(f"  跳过非图片内容: {content_type}")
                return None
            
            # 从URL提取文件名
            parsed_url = urlparse(img_url)
            url_filename = os.path.basename(parsed_url.path)
            
            # 确定文件名
            if url_filename and '.' in url_filename:
                # 使用URL中的文件名
                filename = self.sanitize_filename(url_filename)
            else:
                # 生成基于URL哈希的文件名
                url_hash = hashlib.md5(img_url.encode()).hexdigest()[:12]
                file_ext = self.get_file_extension(img_url, content_type)
                filename = f"image_{url_hash}{file_ext}"
            
            # 确保文件名有扩展名
            if not os.path.splitext(filename)[1]:
                file_ext = self.get_file_extension(img_url, content_type)
                filename += file_ext
            
            filepath = os.path.join(self.output_dir, filename)
            
            # 处理重复文件名
            counter = 1
            original_filepath = filepath
            while os.path.exists(filepath):
                name, ext = os.path.splitext(original_filepath)
                filepath = f"{name}_{counter}{ext}"
                counter += 1
            
            # 保存图片
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            # 验证图片文件
            try:
                with Image.open(filepath) as img:
                    img.verify()
                file_size = os.path.getsize(filepath)
                print(f"  ✓ 下载成功: {os.path.basename(filepath)} ({file_size} bytes)")
                return filepath
            except Exception as e:
                print(f"  ✗ 图片文件损坏: {e}")
                os.remove(filepath)
                return None
            
        except requests.exceptions.RequestException as e:
            print(f"  ✗ 下载失败: {e}")
            return None
        except Exception as e:
            print(f"  ✗ 发生错误: {e}")
            return None
    
    def extract_image_urls(self, soup, base_url):
        """从BeautifulSoup对象中提取所有图片URL"""
        image_urls = []
        
        # 查找所有img标签
        img_tags = soup.find_all('img')
        print(f"找到 {len(img_tags)} 个img标签")
        
        for img in img_tags:
            src = img.get('src')
            if not src:
                continue
            
            # 处理data URL（内联图片）
            if src.startswith('data:'):
                # 可以在这里添加处理data URL的代码
                continue
            
            # 处理相对URL
            if src.startswith('//'):
                full_url = 'https:' + src
            elif src.startswith('/'):
                full_url = urljoin(base_url, src)
            elif not src.startswith(('http://', 'https://')):
                full_url = urljoin(base_url, src)
            else:
                full_url = src
            
            # 去重
            if full_url not in image_urls:
                image_urls.append(full_url)
        
        # 查找CSS背景图片（可选）
        # 这里可以添加解析CSS背景图片的代码
        
        return image_urls
    
    def scrape_website(self, url):
        """爬取指定网站的所有图片"""
        print(f"开始爬取: {url}")
        
        try:
            # 获取网页内容
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            response.encoding = response.apparent_encoding
            
            # 解析HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 提取图片URL
            image_urls = self.extract_image_urls(soup, url)
            
            print(f"发现 {len(image_urls)} 个唯一图片URL")
            
            # 下载图片
            successful_downloads = 0
            for i, img_url in enumerate(image_urls, 1):
                print(f"[{i}/{len(image_urls)}] ", end="")
                result = self.download_image(img_url, url)
                if result:
                    successful_downloads += 1
            
            # 输出总结
            print("\n" + "="*50)
            print("爬取完成!")
            print(f"成功下载: {successful_downloads}/{len(image_urls)} 张图片")
            print(f"保存路径: {os.path.abspath(self.output_dir)}")
            
            return successful_downloads
            
        except requests.exceptions.RequestException as e:
            print(f"访问网页失败: {e}")
            return 0
        except Exception as e:
            print(f"发生错误: {e}")
            return 0

def main():
    """主函数"""

    # 设置输出目录
    output_dir = "Pictures"
    
    # 创建爬虫实例
    scraper = StaticImageScraper(output_dir)

    # 定义要爬取的网址

    url = "https://example.com"
    
    # 开始爬取
    
    scraper.scrape_website(url)

if __name__ == "__main__":
    main()