"""Fine-tune YOLO. Example: python train_yolo.py --data dataset.yaml --epochs 80"""
import argparse
from ultralytics import YOLO
p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--epochs',type=int,default=80);p.add_argument('--imgsz',type=int,default=640);p.add_argument('--model',default='yolov8n.pt');a=p.parse_args()
m=YOLO(a.model);m.train(data=a.data,epochs=a.epochs,imgsz=a.imgsz,project='runs/animal_detection',name='breedwise_detector')
print('Copy runs/animal_detection/breedwise_detector/weights/best.pt to models/yolo_animal.pt')
