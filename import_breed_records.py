"""Import documented local records. CSV columns are listed in data template."""
import csv,sys
from datetime import datetime
from database import get_db,init_db
def main(path):
 init_db();db=get_db();n=0
 with open(path,newline='',encoding='utf-8-sig') as f:
  for x in csv.DictReader(f):
   needed=['animal_category','breed','latitude','longitude','source_name']
   if any(not x.get(k) for k in needed): print('Skip incomplete row',x);continue
   db.execute('INSERT INTO nearby_breed_records(animal_category,breed,village,district,state,latitude,longitude,source_name,verified,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(x['animal_category'],x['breed'],x.get('village'),x.get('district'),x.get('state'),float(x['latitude']),float(x['longitude']),x['source_name'],1 if x.get('verified')=='1' else 0,datetime.utcnow().isoformat()));n+=1
 db.commit();db.close();print('Imported',n,'records')
if __name__=='__main__':
 if len(sys.argv)!=2: raise SystemExit('Usage: python import_breed_records.py data/records.csv')
 main(sys.argv[1])
