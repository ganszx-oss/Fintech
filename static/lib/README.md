# 前端依赖下载说明

为了支持离线部署（不依赖外部 CDN），需要将以下文件下载到 `static/lib/` 目录：

## 下载文件清单

### 1. Vue 3
- **文件名**: `vue.esm-browser.js`
- **版本**: 3.x (建议 3.4.x)
- **下载地址**: https://unpkg.com/vue@3/dist/vue.esm-browser.js
- **保存路径**: `static/lib/vue.esm-browser.js`

### 2. ECharts
- **文件名**: `echarts.min.js`
- **版本**: 5.x (建议 5.5.x)
- **下载地址**: https://cdnjs.cloudflare.com/ajax/libs/echarts/5.5.0/echarts.min.js
- **保存路径**: `static/lib/echarts.min.js`

### 3. TailwindCSS
- **文件名**: `tailwindcss.js`
- **版本**: 3.x (建议 3.4.x)
- **下载地址**: https://cdn.tailwindcss.com
- **注意**: 直接下载到的内容是完整的 CSS，但 Tailwind 官方推荐使用构建工具。对于快速部署，可以使用以下方式：
  - 保存为 `static/lib/tailwindcss.js` (内容是 CDN 返回的完整 CSS 转为 JS 的形式)
  - 或者使用本地 CSS 文件，参见 [Tailwind CSS CLI](https://tailwindcss.com/docs/installation)

### 4. Font Awesome
- **文件名**: `fontawesome.min.css`
- **版本**: 6.x (建议 6.4.x)
- **下载地址**: https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css
- **保存路径**: `static/lib/fontawesome.min.css`

## 快速下载脚本

在项目根目录下执行以下 PowerShell 脚本（保存为 `download-deps.ps1`）：

```powershell
# 创建目录
New-Item -ItemType Directory -Force -Path static\lib

# 下载 Vue
Invoke-WebRequest -Uri "https://unpkg.com/vue@3.4.21/dist/vue.esm-browser.js" -OutFile "static\lib\vue.esm-browser.js"

# 下载 ECharts
Invoke-WebRequest -Uri "https://cdnjs.cloudflare.com/ajax/libs/echarts/5.5.0/echarts.min.js" -OutFile "static\lib\echarts.min.js"

# 下载 Font Awesome
Invoke-WebRequest -Uri "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" -OutFile "static\lib\fontawesome.min.css"

# Tailwind CSS (使用完整版本)
$tailwindResponse = Invoke-WebRequest -Uri "https://cdn.tailwindcss.com" -UseBasicParsing
$tailwindResponse.Content | Out-File "static\lib\tailwindcss.js" -Encoding UTF8

Write-Host "前端依赖下载完成！"
```

然后运行：
```powershell
powershell -ExecutionPolicy Bypass -File download-deps.ps1
```

## 验证

下载完成后，目录结构应该是：
```
static/
├── lib/
│   ├── vue.esm-browser.js
│   ├── echarts.min.js
│   ├── fontawesome.min.css
│   ├── tailwindcss.js (或 tailwindcss.css)
│   └── README.md
├── js/
│   ├── main.js
│   └── composables/
└── index.html
```

## 修改 index.html

下载完成后，`index.html` 已更新为使用本地资源（见 `index.html` 中的引用路径）。