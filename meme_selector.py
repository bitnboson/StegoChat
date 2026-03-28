import os
import pandas as pd
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

class MemeSelector:
    def __init__(self, labels_file="memes/labels.csv", memes_dir="memes/images", model_name="all-MiniLM-L6-v2"):
        self.labels_file = labels_file
        self.memes_dir = memes_dir
        self.model_name = model_name
        safe_model_name = model_name.replace("/", "_")
        self.embeddings_file = f"memes/embeddings_{safe_model_name}.npy"
        self.df = None
        self.embeddings = None
        self.model = None
        self.load_data()

    def load_data(self):
        print(f"Loading meme dataset from {self.labels_file}...")
        try:
            self.df = pd.read_csv(self.labels_file)
            # Combine text_ocr and text_corrected if available to make a richer text representation
            self.df['search_text'] = self.df.get('text_corrected', pd.Series(dtype=str)).fillna('') + " " + self.df.get('text_ocr', pd.Series(dtype=str)).fillna('')
            self.df['search_text'] = self.df['search_text'].str.strip()
            
            # Fallback to image_name if no search_text exists
            self.df.loc[self.df['search_text'] == "", 'search_text'] = self.df.loc[self.df['search_text'] == "", 'image_name']
            
            if os.path.exists(self.embeddings_file):
                print(f"Found cached embeddings at {self.embeddings_file}. Loading...")
                self.embeddings = np.load(self.embeddings_file)
                # Ensure the number of embeddings matches the dataframe
                if len(self.embeddings) != len(self.df):
                    print("Embeddings length mismatch. Rebuilding embeddings.")
                    self._build_embeddings()
            else:
                print(f"No cached embeddings found. Generatings embeddings for {len(self.df)} memes...")
                self._build_embeddings()

            # Load model immediately for querying
            if self.model is None:
                self.model = SentenceTransformer(self.model_name)
                
            print(f"MemeSelector initialized with {len(self.df)} memes.")
        except Exception as e:
            print(f"Error initializing MemeSelector: {e}")
            self.df = None
            self.embeddings = None

    def _build_embeddings(self):
        print(f"Downloading/Loading SentenceTransformer model '{self.model_name}' to build embeddings...")
        self.model = SentenceTransformer(self.model_name)
        texts = self.df['search_text'].tolist()
        print(f"Encoding {len(texts)} texts... This might take a minute.")
        
        # sentence-transformers encodes efficiently
        self.embeddings = self.model.encode(texts, batch_size=256, show_progress_bar=True)
        print(f"Encoding complete. Saving to {self.embeddings_file}...")
        np.save(self.embeddings_file, self.embeddings)

    def select_meme(self, query, recent_history_image_names):
        if self.df is None or self.embeddings is None or len(self.df) == 0:
            print("Meme dataset or embeddings not available.")
            return None

        query_embedding = self.model.encode([query])[0]
        
        similarities = cosine_similarity([query_embedding], self.embeddings)[0]
        
        # Sort indices by similarity descending
        sorted_indices = np.argsort(similarities)[::-1]
        
        for idx in sorted_indices:
            image_name = self.df.iloc[idx]['image_name']
            
            # Check against recent history (last 30 memes)
            if image_name not in recent_history_image_names:
                meme_path = os.path.join(self.memes_dir, image_name)
                if os.path.exists(meme_path):
                    return meme_path
                else:
                    print(f"Meme file not found: {meme_path}")
        
        # Fallback if somehow all top matches are in history or missing files
        for idx in sorted_indices:
            image_name = self.df.iloc[idx]['image_name']
            meme_path = os.path.join(self.memes_dir, image_name)
            if os.path.exists(meme_path):
                return meme_path
                
        return None
