# Common packages
import numpy as np
import getpass
#import matplotlib.pyplot as plt
import snowflake.connector
import media_content_tools as mct

from gensim.test.utils import common_texts
from gensim.corpora.dictionary import Dictionary
from gensim.models import *
from gensim.corpora import MalletCorpus
from gensim.test.utils import datapath, get_tmpfile, common_texts

# TensorFlow
import tensorflow as tf
from tensorflow import keras
import ipdb

import os
import psutil
import sys
import json
from datetime import datetime
from datetime import timedelta
import csv
import string
import pickle
import traceback

from article_entry import article_entry

# Launch in snowflake context
def launch_in_context(func, **kwargs):
    ctx = snowflake.connector.connect(
        authenticator='https://schibsted.okta.com/',
        user=os.environ.get('SNOWFLAKE_USER', 'dmytro.siniukov@schibsted.com'),
        password=getpass.getpass('Enter your OKTA password:'),
        account=os.environ.get('SNOWFLAKE_ACCOUNT', 'schibsted.eu-west-1')
        )
    cs = ctx.cursor()
    try:
        func(cs, kwargs)
    finally:
        cs.close()
        ctx.close()

lda = LdaModel.load("data/lda/lda.pickle")
capi_client = mct.CAPIClient(
    username=os.environ.get("CAPI_USERNAME", "data_prod"),
    password=os.environ["CAPI_PASSWORD"],
    provider="ap",
    base_url="https://content.api.plan3.se",
)

stopwords = article_entry.stopwords
translate_table = article_entry.translate_table

tag_to_id = None
sec_to_id = None
misc_vars = None
with open('data/stats/tags_2017-01-01.pickle', 'rb') as pickle_file:
    tag_to_id = pickle.load(pickle_file)
with open('data/stats/secs_2017-01-01.pickle', 'rb') as pickle_file:
    sec_to_id = pickle.load(pickle_file)
with open('data/stats/vars_2017-01-01.pickle', 'rb') as pickle_file:
    misc_vars = pickle.load(pickle_file)
table_size = misc_vars["table_size"]
max_collision_num = misc_vars["max_collision_num"]
lda_vec_len = article_entry.lda_vec_len
max_num_tags = article_entry.max_num_tags
max_id_length = article_entry.max_id_length
entry_size = article_entry.entry_size()
offset = entry_size-max_id_length
default_id = b'\0'*max_id_length


def _int64_feature(value):
    return tf.train.Feature(int64_list=tf.train.Int64List(value=value))

def _bytes_feature(value):
    return tf.train.Feature(bytes_list=tf.train.BytesList(value=value))

def _float_feature(value):
    return tf.train.Feature(float_list=tf.train.FloatList(value=value))

def try_to_int(s, default_val=-1):
    try:
        val = int(s)
        return val
    except ValueError:
        return default_val
    
def fetch_article(f, article_id):
    hash_code = hash(article_id) % table_size
    #print(hash_code)
    article_idb = article_id.encode("ASCII").ljust(max_id_length, b'\0')
    
    #f = open(r'./articles/table.dat', 'rb')
    pointer = hash_code*entry_size + offset
    f.seek(pointer)
    curr_id = f.read(max_id_length)
    i = 0
    while curr_id != article_idb:
        if i == max_collision_num:
            return None
        i += 1
        pointer += entry_size
        f.seek(pointer)
        curr_id = f.read(max_id_length)

    f.seek(pointer - offset)
    article_bytes = f.read(entry_size)
    #f.close()
    return article_entry.from_bytes(article_bytes)


def fetch_data(cs, kwargs):
    
    af = kwargs["af"]
    
    query3 = """
WITH impressions AS
(SELECT PAYLOAD:"@id" AS row_id, SPLIT_PART(SPID_ID,':', -1) AS user_id, SPLIT(PAYLOAD:object:"@id", ':')[5]::VARCHAR AS article_id,
 PARSE_JSON(PAYLOAD:object:"spt:custom"):"spt:position" AS impression_position, published_utc
 FROM "SCHIBSTED_MAIN"."RAW_STAGING_AREA"."AFTENPOSTEN_BEHAVIOURAL_RED"
 WHERE
  type='View' AND PAYLOAD:object:"@type"='UIElement' AND published_utc BETWEEN $from_date and $to_date AND
   SPLIT_PART(SPID_ID,':', -2) = 'user' AND SPLIT_PART(SPID_ID,':', -1) != 'undefined' AND LENGTH(article_id) < 11
),

clicks AS
(SELECT PAYLOAD:"@id" AS row_id, SPLIT_PART(t.SPID_ID,':', -1) AS user_id, SPLIT(t.PAYLOAD:object:"@id", ':')[3] AS article_id, t.published_utc AS published_utc
FROM "SCHIBSTED_MAIN"."RAW_STAGING_AREA"."AFTENPOSTEN_BEHAVIOURAL_RED" AS t
WHERE
    t.type='View'
    AND t.PAYLOAD:object:"@type" IN ('Article', 'SalesPoster')
    AND LENGTH(article_id) < 11
    AND t.published_utc BETWEEN $from_date_history and $to_date_click
    AND EXISTS (SELECT 1 FROM impressions WHERE impressions.user_id = SPLIT_PART(t.SPID_ID,':', -1))
)

SELECT
  '',
  MAX(t1.user_id) AS user_id,
  MAX(t1.article_id) AS article_id,
  MAX(t1.impression_position) AS impression_position,
  COUNT(DISTINCT t2.row_id) AS num_clicks,
  MAX(t1.published_utc) AS impress_time,
  MIN(t2.published_utc) AS earliest_click,
  MIN(users.published_utc) AS min_user_click,
  AVG(distinct datediff('second', users.published_utc, t1.published_utc)) AS avg_user_click,
  MAX(users.published_utc) AS max_user_click,
  LISTAGG(distinct CASE WHEN (datediff('second', users.published_utc, t1.published_utc) < ($user_history_len/3)) THEN users.article_id ELSE '' END, ',') AS user_history_recent,
  LISTAGG(distinct CASE WHEN (datediff('second', users.published_utc, t1.published_utc) > ($user_history_len/3)) THEN users.article_id ELSE '' END, ',') AS user_history
  
FROM impressions AS t1
 LEFT JOIN clicks AS t2
  ON t1.user_id = t2.user_id AND t1.article_id = t2.article_id
 LEFT JOIN clicks AS users
  ON t1.user_id = users.user_id AND datediff('second', users.published_utc, t1.published_utc) BETWEEN 0 and $user_history_len
GROUP BY t1.row_id
ORDER BY impress_time;
    """
    
    start_date_str = '2018-10-11 00:00:00'
    snow_date_frmt = '%Y-%m-%d %H:%M:%S.%f'
    cs.execute("SET from_date = '{0}';".format(start_date_str))
    from_date = datetime.strptime(start_date_str, '%Y-%m-%d %H:%M:%S')
    interval_hours = 2
    num_iter = 1500
    max_click_lag = 300
    
    num_samples = 0
    num_art_positions = 0
    #num_user_vectors = 0

    #tag_to_id = {}
    num_tags = len(tag_to_id)
    #sec_to_id = {}
    num_secs = len(sec_to_id)

    article_title_frac = 0.7
    user_article_title_frac = 0.4

    #article_cache_size = 10000
    #curr_articles = set()
    #curr_rows = []
    
    user_recent_history_frac = 0.3
    
    cs.execute("set CLIENT_SESSION_KEEP_ALIVE = TRUE;")
    
    with tf.python_io.TFRecordWriter("data_3.tfrecords") as tf_writer:

        for i in range(num_iter):
            try:
                cs.execute("SET to_date = dateadd(hour, {0}, $from_date);".format(interval_hours))
                cs.execute("SET max_click_lag = {0};".format(max_click_lag))
                cs.execute("SET user_history_len = 864000;")
                cs.execute("SET from_date_history = dateadd(second, -($user_history_len), $from_date);")
                cs.execute("SET to_date_click = dateadd(second, $max_click_lag, $to_date);")
                cs.execute(query3)

                log_line = "{0}: Current batch - {1}".format(datetime.now(), i)
                print(log_line)
                with open("tfrecords_writing_log2.log", 'a+') as fw:
                    fw.write(log_line + '\n')

                for (i, row) in enumerate(cs):

                    first_click = row[6]
                    if first_click is not None:
                        diff_sec = (first_click - row[5]).total_seconds()
                        if (diff_sec < 0 or diff_sec > max_click_lag):
                            continue
                    
                    #curr_articles.add(row[2])
                    #user_history_articles = [article.split('|')[0] for article in user_history]

                    #if len(user_history) > 1 or user_history[0]:
                    #    curr_articles.update(user_history_articles)
                    #else:
                    #    user_history = []

                    #curr_rows.append((row, user_history))

                    #if len(curr_articles) > article_cache_size:
                    #    article_by_id = {article.id: article for article in capi_client.get_by_ids(curr_articles)}
                    #    curr_articles.clear()

                    #    for (row, user_history) in curr_rows:
                    article_id = row[2]
                    #the_article = article_by_id.get(article_id, None)
                    the_article = fetch_article(af, article_id)
                    if the_article is None:
                        #print('CAPI fail...')
                        continue
                    
                    lu_ts = the_article.updated
                    #last_updated = datetime.fromtimestamp(lu_ts)
                    #last_updated = datetime.strftime(the_article.updated, '%Y-%m-%dT%H:%M:%SZ')
                    impr_timestamp = row[5].timestamp()
                    
                    if (lu_ts > impr_timestamp):
                        #print('Updated after...')
                        continue
                    
                    label = 0
                    if int(row[4]) > 0:
                        label = 1
                    else:
                        # To balance the distribution of classes
                        if np.random.sample() > 0.05:
                            continue
                    
                    article_pos = try_to_int(row[3].strip('"'))
                    

                    #created = datetime.strptime(the_article.created, '%Y-%m-%dT%H:%M:%SZ')
                    #published = datetime.strptime(the_article.published, '%Y-%m-%dT%H:%M:%SZ')

                    # Building the article and user embedding vectors
                    article_vector = (1-article_title_frac)*the_article.article_vector + article_title_frac*the_article.article_title_vector
                    
                    user_vector = np.zeros(100)
                    user_vector_recent = np.zeros(100)
                    num_user_articles = [0] # subtracting one for the article
                    num_recent_articles = [0]
                    #first = True
                    vec_ref = None
                    #coef = None
                    #article = None
                    num_ref = None

                    #num_recent = int(np.ceil(len(user_history)*user_recent_history_frac))
                    #last_click_date = 0
                    #last_recent_date = 0
                    
                    min_user_click_date = 0
                    if row[7] is not None:
                        min_user_click_date = row[7].timestamp()
                    avg_user_click_date = 0
                    if row[8] is not None:
                        avg_user_click_date = row[8]
                    max_user_click_date = 0
                    if row[9] is not None:
                        max_user_click_date = row[9].timestamp()
                    
                    user_history_recent = row[-2].split(',')
                    user_history_old = row[-1].split(',')
                    num_recent = len(user_history_recent)
                    user_history = user_history_recent+user_history_old
                    if (len(user_history) == 1 and not user_history[0]):
                        user_history = []
                    else:
                        for i in range(len(user_history)):
                            if not user_history[i]:
                                continue
                            article = fetch_article(af, user_history[i]) #.split('|')[0])
                            if article is not None:
                                if i < num_recent:
                                    vec_ref = user_vector_recent
                                    num_ref = num_recent_articles
                                else:
                                    vec_ref = user_vector
                                    num_ref = num_user_articles
                                vec_ref += ((1-user_article_title_frac)*article.article_vector +
                                                       user_article_title_frac*article.article_title_vector)
                                num_ref[0] += 1
                        #last_click_date = int(datetime.strptime(user_history[0].split('|')[1], snow_date_frmt).timestamp())
                        #last_recent_date = int(datetime.strptime(user_history[num_recent-1].split('|')[1], snow_date_frmt).timestamp())

                    #tags = np.repeat(-1, max_num_tags)
                    tags = the_article.tags_nums
                    sec_id = the_article.section_num

                    #mean_tensor[0] += article_vector
                    if num_user_articles[0] == 0:
                        user_vector[0] = -1
                    else:
                        user_vector /= num_user_articles[0]

                    if num_recent_articles[0] == 0:
                        user_vector_recent[0] = -1
                    else:
                        user_vector_recent /= num_recent_articles[0]

                    if article_pos != -1:
                        num_art_positions += 1
                    num_samples += 1

                    example = tf.train.Example(features=tf.train.Features(feature={
                        'article_vector': _float_feature(article_vector),
                        'user_vector': _float_feature(user_vector),
                        'user_vector_recent': _float_feature(user_vector_recent),
                        'last_click_date': _int64_feature([int(max_user_click_date)]),  #[last_click_date]),
                        'avg_click_date': _int64_feature([int(avg_user_click_date)]),   #[last_recent_date]),
                        'first_click_date': _int64_feature([int(min_user_click_date)]),
                        'article_position': _int64_feature([article_pos]),
                        'created': _int64_feature([the_article.created]),
                        'published': _int64_feature([the_article.published]),
                        'updated': _int64_feature([lu_ts]),
                        'lifetime': _int64_feature([the_article.lifetime]),
                        'hotness': _int64_feature([the_article.hotness]),
                        'impression_date': _int64_feature([int(impr_timestamp)]),
                        'section': _int64_feature([sec_id]),
                        'tags': _int64_feature(tags.tolist()),
                        'history_length': _int64_feature([len(user_history)]),
                        'label': _int64_feature([label])
                        #'time_since_published': _int64_feature([int(impr_timestamp-published.timestamp())]),
                        #'impression_time': _int64_feature([impr_timestamp % (60*60*24)])
                    }))
                    tf_writer.write(example.SerializeToString())
                    
                    #curr_rows.clear()
            
                # Dumping local variables
                other_vars = {}
                other_vars['num_samples'] = num_samples
                other_vars['num_art_positions'] = num_art_positions

                pickle_out = open("vars_{0}.pickle".format(i),"wb")
                pickle.dump(other_vars, pickle_out)
                pickle_out.close()

                #pickle_out = open("tags{0}.pickle".format(i),"wb")
                #pickle.dump(tag_to_id, pickle_out)
                #pickle_out.close()

                #pickle_out = open("secs{0}.pickle".format(i),"wb")
                #pickle.dump(sec_to_id, pickle_out)
                #pickle_out.close()

                from_date = from_date + timedelta(hours=interval_hours)
                cs.execute("SET from_date = $to_date;")
                
            except Exception as e:
                with open("tfrecords_writing_log2.log", 'a+') as fw:
                    fw.write("{0}: {1}".format(datetime.now(), traceback.format_exception(*sys.exc_info())))
                    continue

try:
    with open(r'data/articles/table.dat', 'rb') as af:
        launch_in_context(fetch_data, af=af)
except Exception as e:
    with open("tfrecords_writing_log2.log", 'a+') as fw:
        fw.write("{0}: {1}".format(datetime.now(), traceback.format_exception(*sys.exc_info())))

