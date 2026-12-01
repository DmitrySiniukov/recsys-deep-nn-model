import numpy as np
import sys
import string

class article_entry:
    
    max_id_length = 10
    max_num_tags = 7
    lda_vec_len = 100
    stopwords = set("""alle andre arbeid at av bare begge ble blei bli blir blitt bort bra bruke både båe da de deg dei deim
deira deires dem den denne der dere deres det dette di din disse ditt du dykk dykkar då eg ein eit eitt eller elles
en ene eneste enhver enn er et ett etter folk for fordi forsûke fra få før fûr fûrst gjorde gjûre god gå ha hadde
han hans har hennar henne hennes her hjå ho hoe honom hoss hossen hun hva hvem hver hvilke hvilken hvis hvor hvordan
hvorfor i ikke ikkje ingen ingi inkje inn innen inni ja jeg kan kom korleis korso kun kunne kva kvar kvarhelst kven
kvi kvifor lage lang lik like makt man mange me med medan meg meget mellom men mens mer mest mi min mine mitt mot
mye mykje må måte navn ned nei no noe noen noka noko nokon nokor nokre ny nå når og også om opp oss over part punkt
på rett riktig samme sant seg selv si sia sidan siden sin sine sist sitt sjøl skal skulle slik slutt so som somme
somt start stille så sånn tid til tilbake tilstand um under upp ut uten var vart varte ved verdi vere verte vi
vil ville vite vore vors vort vår være vært vöre vört å""".split())
    translate_table = dict((ord(char), None) for char in string.punctuation)
    
    @classmethod
    def entry_size(cls):
        return ((24+(article_entry.lda_vec_len*8))+(4*article_entry.max_num_tags)) + article_entry.max_id_length
    
    
    @classmethod
    def from_bytes(cls, article_bytes):
        created = int.from_bytes(article_bytes[0:4], byteorder=sys.byteorder, signed=False)
        published = int.from_bytes(article_bytes[4:8], byteorder=sys.byteorder, signed=False)
        updated = int.from_bytes(article_bytes[8:12], byteorder=sys.byteorder, signed=False)
        lifetime = int.from_bytes(article_bytes[12:16], byteorder=sys.byteorder, signed=False)
        hotness = int.from_bytes(article_bytes[16:20], byteorder=sys.byteorder, signed=False)
        section = int.from_bytes(article_bytes[20:24], byteorder=sys.byteorder, signed=False)
        article_vector = np.frombuffer(article_bytes[24:(24+(article_entry.lda_vec_len*4))], dtype=np.float32)
        article_title_vector = np.frombuffer(
            article_bytes[(24+(article_entry.lda_vec_len*4)):(24+(article_entry.lda_vec_len*8))], dtype=np.float32)
        tags = np.frombuffer(article_bytes[(24+(article_entry.lda_vec_len*8)):((24+(article_entry.lda_vec_len*8))+(4*article_entry.max_num_tags))], dtype=np.int32)
        this_id = article_bytes[-article_entry.max_id_length:].strip(b'\0').decode('ASCII')
        return cls(created, published, updated, lifetime, hotness, \
                   section, article_vector, article_title_vector, tags, this_id)
        
    
    def __init__(self,
                 created_ts,
                 published_ts,
                 updated_ts,
                 lifetime,
                 hotness,
                 section_num,
                 article_vector,
                 article_title_vector,
                 tags_nums,
                 article_id):
        
        self.created = created_ts
        self.published = published_ts
        self.updated = updated_ts
        self.lifetime = lifetime
        self.hotness = hotness
        self.section_num = section_num
        self.article_vector = article_vector
        self.article_title_vector = article_title_vector
        self.tags_nums = tags_nums
        self.id = article_id
    
    def get_bytes(self):
        created_bytes = self.created.to_bytes(4, byteorder=sys.byteorder, signed=False)
        published_bytes = self.published.to_bytes(4, byteorder=sys.byteorder, signed=False)
        updated_bytes = self.updated.to_bytes(4, byteorder=sys.byteorder, signed=False)
        lifetime_bytes = self.lifetime.to_bytes(4, byteorder=sys.byteorder, signed=False)
        hotness_bytes = self.hotness.to_bytes(4, byteorder=sys.byteorder, signed=False)
        section_bytes = self.section_num.to_bytes(4, byteorder=sys.byteorder, signed=False)
        #article_float_bytes = array.array('f', ).tobytes()
        article_float_bytes = np.concatenate((self.article_vector, self.article_title_vector)).tobytes()
        tags_bytes = self.tags_nums.tobytes()
        id_bytes = self.id.encode("ASCII").ljust(article_entry.max_id_length, b'\0')
        
        return created_bytes + published_bytes + updated_bytes + lifetime_bytes + hotness_bytes + section_bytes + \
            article_float_bytes + tags_bytes + id_bytes
        
