import os
# Disable oneDNN/MKLDNN completely
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['PADDLE_DISABLE_GPU'] = '1'
os.environ['DNNL_VERBOSE'] = '0'
os.environ['FLAGS_use_onednn'] = '0'

import paddle
paddle.set_device('cpu')
# Disable oneDNN at paddle level
if hasattr(paddle, 'set_flags'):
    paddle.set_flags({'FLAGS_use_mkldnn': False})

import warnings
warnings.filterwarnings('ignore')

from paddleocr import PaddleOCR
import cv2

print('PaddleOCR version:', getattr(__import__('paddleocr'), '__version__', 'unknown'))
print('PaddlePaddle version:', paddle.__version__)

ocr = PaddleOCR(use_textline_orientation=True, lang='en', device='cpu')

img = cv2.imread(r'C:\Users\premm\OneDrive\Desktop\minpro\Screenshot 2026-03-17 135955.png')
print('Image loaded, shape:', img.shape)

gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
gray = cv2.equalizeHist(gray)
_, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
thresh = cv2.cvtColor(thresh, cv2.COLOR_GRAY2BGR)

try:
    result = ocr.predict(thresh)
    print('Predict succeeded!')
    for i, res in enumerate(result):
        print(f'\n--- Item {i} ---')
        print('  type:', type(res).__name__)
        public_attrs = [x for x in dir(res) if not x.startswith('_')]
        print('  attrs:', public_attrs[:30])
        s = str(res)
        print('  str[:1500]:', s[:1500])
        if i > 2:
            break
except NotImplementedError as e:
    print('NotImplementedError:', e)
    print('Trying alternative approach...')
except Exception as e:
    print('Error:', type(e).__name__, e)
