import numpy as np
from datetime import datetime

class variance_computation:
    def __init__(self, mean_computer):
        self.article_vector_var = np.zeros(100)
        self.user_vector_var = np.zeros(100)
        self.user_vector_recent_var = np.zeros(100)
        self.position_var = 0.0
        self.last_click_date_var = 0.0
        self.avg_click_date_var = 0.0
        self.first_click_date_var = 0.0
        self.other_features_var = np.zeros(29)
        self.mean_computer = mean_computer
        
    def preprocess_sample_and_variance(self, features):
        
        article_vector = features["article_vector"]
        self.article_vector_var += (article_vector - self.mean_computer.article_vector_mean)**2

        user_vector = features["user_vector"]
        if user_vector[0] != -1:
            self.user_vector_var += (user_vector - self.mean_computer.user_vector_mean)**2

        user_vector_recent = features["user_vector_recent"]
        if user_vector_recent[0] != -1:
            self.user_vector_recent_var += (user_vector_recent - self.mean_computer.user_vector_recent_mean)**2

        article_position = features["article_position"]
        if article_position != -1:
            self.position_var += (article_position - self.mean_computer.position_mean)**2

        last_click_date = features["last_click_date"]
        if last_click_date != 0:
            self.last_click_date_var += (last_click_date - self.mean_computer.last_click_date_mean)**2

        avg_click_date = features["avg_click_date"]
        if avg_click_date != 0:
            self.avg_click_date_var += (avg_click_date - self.mean_computer.avg_click_date_mean)**2
            
        first_click_date = features["first_click_date"]
        if first_click_date != 0:
            self.first_click_date_var += (first_click_date - self.mean_computer.first_click_date_mean)**2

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

        section_one_hot = np.zeros(self.mean_computer.num_secs, dtype=np.int8)
        section_one_hot[features["section"]] = 1

        self.other_features_var += (np.concatenate((section_one_hot, other_features)) - self.mean_computer.other_features_mean)**2
        
        
    def normalize(self):
        self.article_vector_var /= self.mean_computer.num_rows
        self.user_vector_var /= self.mean_computer.num_user_vectors
        self.user_vector_recent_var /= self.mean_computer.num_user_vectors_recent
        self.position_var /= self.mean_computer.num_positions
        self.last_click_date_var /= self.mean_computer.num_last_clicks
        self.avg_click_date_var /= self.mean_computer.num_avg_clicks
        self.first_click_date_var /= self.mean_computer.num_first_clicks
        self.other_features_var /= self.mean_computer.num_rows
        self.final_var = np.concatenate((self.article_vector_var,
                                          self.user_vector_var,
                                          self.user_vector_recent_var,
                                          [self.position_var, self.last_click_date_var, self.avg_click_date_var, self.first_click_date_var],
                                          self.other_features_var))
