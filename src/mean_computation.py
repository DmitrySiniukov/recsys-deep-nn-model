import numpy as np
from datetime import datetime

class mean_computation:
    
    def __init__(self, num_secs):
        self.num_rows = 0
        self.num_positive_samp = 0
        self.num_user_vectors = 0
        self.num_user_vectors_recent = 0
        self.num_positions = 0
        self.num_last_clicks = 0
        self.num_avg_clicks = 0
        self.num_first_clicks = 0
        self.num_secs = num_secs

        self.article_vector_mean = np.zeros(100)
        self.user_vector_mean = np.zeros(100)
        self.user_vector_recent_mean = np.zeros(100)
        self.position_mean = 0.0
        self.last_click_date_mean = 0.0
        self.avg_click_date_mean = 0.0
        self.first_click_date_mean = 0.0
        self.other_features_mean = np.zeros(29)
    
    def preprocess_sample_and_mean(self, features):
        self.num_rows += 1
        self.num_positive_samp += features['label']
        
        article_vector = features["article_vector"]
        self.article_vector_mean += article_vector

        user_vector = features["user_vector"]
        if user_vector[0] != -1:
            self.user_vector_mean += user_vector
            self.num_user_vectors += 1

        user_vector_recent = features["user_vector_recent"]
        if user_vector_recent[0] != -1:
            self.user_vector_recent_mean += user_vector_recent
            self.num_user_vectors_recent += 1

        article_position = features["article_position"]
        if article_position != -1:
            self.position_mean += article_position
            self.num_positions += 1

        last_click_date = features["last_click_date"]
        if last_click_date != 0:
            self.last_click_date_mean += last_click_date
            self.num_last_clicks += 1

        avg_click_date = features["avg_click_date"]
        if avg_click_date != 0:
            self.avg_click_date_mean += avg_click_date
            self.num_avg_clicks += 1
            
        first_click_date = features["first_click_date"]
        if first_click_date != 0:
            self.first_click_date_mean += first_click_date
            self.num_first_clicks += 1

        impression_date_stamp = features["impression_date"]
        impression_date = datetime.fromtimestamp(impression_date_stamp)
        other_features = [
            impression_date_stamp - features["created"],
            impression_date_stamp - features["published"],
            impression_date_stamp - features["updated"],
            features["lifetime"],
            features["hotness"],
            impression_date.weekday(),
            impression_date.hour,
            impression_date.minute,
            features["history_length"]
        ]

        section_one_hot = np.zeros(self.num_secs, dtype=np.int8)
        section_one_hot[features["section"]] = 1

        self.other_features_mean += np.concatenate((section_one_hot, other_features))

        #return np.concatenate((article_vector, user_vector, user_vector_recent, section_one_hot, other_features))
    
    def normalize(self):
        self.article_vector_mean /= self.num_rows
        self.user_vector_mean /= self.num_user_vectors
        self.user_vector_recent_mean /= self.num_user_vectors_recent
        self.position_mean /= self.num_positions
        self.last_click_date_mean /= self.num_last_clicks
        self.avg_click_date_mean /= self.num_avg_clicks
        self.first_click_date_mean /= self.num_first_clicks
        self.other_features_mean /= self.num_rows
        
        self.final_mean = np.concatenate((self.article_vector_mean,
                                          self.user_vector_mean,
                                          self.user_vector_recent_mean,
                                          [self.position_mean, self.last_click_date_mean, self.avg_click_date_mean, self.first_click_date_mean],
                                          self.other_features_mean))
