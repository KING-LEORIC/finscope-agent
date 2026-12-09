"""Reference DDL and real CSV matching check, NOT production ETL or KRX API client.
Run from repository root with --dart and --krx. Temporary DB is removed.
"""
import argparse
import csv
import hashlib
import re
import sqlite3
import tempfile
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

RAW = 'rcept_no reprt_code bsns_year corp_code sj_div sj_nm account_id account_nm account_detail thstrm_nm thstrm_amount frmtrm_nm frmtrm_amount bfefrmtrm_nm bfefrmtrm_amount ord currency corp_name stock_code used_fs_div thstrm_add_amount'.split()
KRX = 'ISU_CD ISU_SRT_CD ISU_NM ISU_ABBRV ISU_ENG_NM LIST_DD MKT_TP_NM SECUGRP_NM SECT_TP_NM KIND_STKCERT_TP_NM PARVAL LIST_SHRS'.split()
CODE = re.compile(r'[0-9A-Z]{6}')

def require(ok, message):
    if not ok:
        raise ValueError(message)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dart', type=Path, required=True)
    parser.add_argument('--krx', type=Path, required=True)
    parser.add_argument('--as-of', default='2026-12-04', help='API CSV reference date (YYYY-MM-DD)')
    args = parser.parse_args()
    date.fromisoformat(args.as_of)
    with args.dart.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    now = datetime.now(timezone(timedelta(hours=9))).isoformat()
    with tempfile.TemporaryDirectory() as tmp:
        db = sqlite3.connect(Path(tmp) / 'verify.db')
        db.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))
        with db, args.dart.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            require(reader.fieldnames == RAW, 'DART column mismatch')
            db.execute('INSERT INTO datasets VALUES (1,?,?,?,?,?)', (args.dart.name,digest,2025,1,now))
            companies = {}
            batch = []
            count = 0
            insert = 'INSERT INTO raw_financials VALUES (' + ','.join('?' for _ in range(23)) + ')'
            for count, row in enumerate(reader, 1):
                require(None not in row and all(v is not None for v in row.values()), 'Malformed DART row')
                require(row['bsns_year']=='2025' and row['reprt_code']=='11011', 'Unexpected report')
                require(row['currency'] in {'KRW','USD','CNY','JPY'}, 'Unexpected currency')
                corp, name, code = (row[k] for k in ('corp_code','corp_name','stock_code'))
                if corp not in companies:
                    require(CODE.fullmatch(code), 'Bad DART stock code')
                    db.execute('INSERT INTO companies VALUES (?,?,?)',(corp,name,code))
                    companies[corp] = (name,code)
                require(companies[corp]==(name,code), 'Inconsistent company')
                batch.append((1,count,*(row[k] for k in RAW)))
                if len(batch)>=10000:
                    db.executemany(insert,batch); batch.clear()
            db.executemany(insert,batch)
            db.execute('UPDATE datasets SET row_count=? WHERE dataset_id=1',(count,))
        codes = {code: corp for corp, (_,code) in companies.items()}
        with db, args.krx.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            require(reader.fieldnames==KRX,'KRX API column mismatch')
            rows = list(reader)
            require(rows and all(None not in r and all(v is not None for v in r.values()) for r in rows),'Bad KRX rows')
            require(all(CODE.fullmatch(r['ISU_SRT_CD']) for r in rows),'Bad KRX code')
            require(len({r['ISU_SRT_CD'] for r in rows})==len(rows),'Duplicate KRX code')
            require(len({r['ISU_CD'] for r in rows})==len(rows),'Duplicate ISIN')
            require({r['MKT_TP_NM'] for r in rows}=={'KOSPI','KOSDAQ'}, 'Both markets required')
            db.execute('INSERT INTO sync_history VALUES (1,?,?,?,?,?,?,?)',('CSV',args.as_of,now,now,'SUCCESS',len(rows),None))
            for r in rows:
                iso = datetime.strptime(r['LIST_DD'],'%Y%m%d').date().isoformat()
                db.execute('INSERT INTO krx_listings VALUES ('+','.join('?' for _ in range(15))+')', (
                    r['ISU_SRT_CD'],codes.get(r['ISU_SRT_CD']),r['ISU_CD'],r['ISU_NM'],r['ISU_ABBRV'],r['ISU_ENG_NM'],iso,r['MKT_TP_NM'],r['SECUGRP_NM'],r['SECT_TP_NM'],r['KIND_STKCERT_TP_NM'],r['PARVAL'],r['LIST_SHRS'],args.as_of,1))
        def scalar(sql): return db.execute(sql).fetchone()[0]
        totals = {'raw_rows':scalar('SELECT count(*) FROM raw_financials'), 'companies':scalar('SELECT count(*) FROM companies'), 'krx':scalar('SELECT count(*) FROM krx_listings'), 'matched':scalar('SELECT count(*) FROM v_listed_companies'), 'matched_rows':scalar('SELECT count(*) FROM raw_financials r JOIN v_listed_companies c USING(corp_code)'), 'krx_unmatched':scalar('SELECT count(*) FROM krx_listings WHERE corp_code IS NULL')}
        require(totals['raw_rows']==count,'Raw count mismatch')
        require(db.execute('PRAGMA foreign_key_check').fetchall()==[], 'FK check failed')
        require(scalar('PRAGMA integrity_check')=='ok','Integrity check failed')
        # Transaction rollback proof: no committed listing change on exception.
        try:
            with db:
                db.execute('DELETE FROM krx_listings')
                raise RuntimeError('simulate interrupted update')
        except RuntimeError:
            pass
        require(scalar('SELECT count(*) FROM v_listed_companies')==totals['matched'],'Rollback failed')
        print('SHA256:',digest)
        print(totals)
        print('markets:',db.execute('SELECT market,count(*),count(corp_code) FROM krx_listings GROUP BY market').fetchall())
        if digest=='807dedd44e1d0055487765532c75f4c912e5b76fc36aa71d7e6798334d891210' and args.as_of=='2026-12-04':
            require(totals==dict(raw_rows=503190,companies=2791,krx=2772,matched=2602,matched_rows=473201,krx_unmatched=170),'Baseline mismatch')
        print('PASS: DDL, raw counts, exact match, integrity, rollback (reference only)')
        db.close()

if __name__ == '__main__':
    main()
