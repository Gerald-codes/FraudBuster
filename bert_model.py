import pandas as pd
import torch
from sklearn.model_selection import train_test_split
from transformers import BertTokenizer, BertForSequenceClassification, Trainer, TrainingArguments
from torch.utils.data import Dataset

# Load the dataset into a pandas DataFrame
data = pd.read_csv('dataset/fake_reviews.csv')

# Display the first few rows to inspect the data
print(data.head())

# Check for missing values
print(data.isnull().sum())

# Remove rows with missing reviews (if any)
data = data.dropna(subset=['text_'])

# Drop the 'category' and 'rating' columns
data = data.drop(columns=['category', 'rating'])

# Map 'CG' to 1 and 'OR' to 0 for binary classification
data['label'] = data['label'].map({'CG': 1, 'OR': 0})

# Check the mapping
print(data[['label', 'text_']].head())

# Tokenization function
def tokenize_function(text):
    return tokenizer(text, padding=True, truncation=True, max_length=512)

# Apply the tokenization function to the 'text_' column
tokenizer = BertTokenizer.from_pretrained('bert-base-uncased')

# Apply tokenizer to the dataset
data['input_ids'] = data['text_'].apply(lambda x: tokenize_function(x)['input_ids'])

class ReviewDataset(Dataset):
    def __init__(self, input_ids, labels):
        self.input_ids = input_ids
        self.labels = labels

    def __getitem__(self, idx):
        item = {'input_ids': torch.tensor(self.input_ids[idx]), 'labels': torch.tensor(self.labels[idx])}
        return item

    def __len__(self):
        return len(self.labels)
# Split the data into training and testing sets (80% train, 20% test)
# Reduce the size of the dataset to 1000 samples (for faster training)
sampled_data = data.sample(n=1000, random_state=42)
X_train, X_test, y_train, y_test = train_test_split(sampled_data['input_ids'], sampled_data['label'], test_size=0.2, random_state=42)

# Create PyTorch datasets
train_dataset = ReviewDataset(X_train.tolist(), y_train.tolist())
test_dataset = ReviewDataset(X_test.tolist(), y_test.tolist())

# Load pre-trained BERT model for sequence classification
model = BertForSequenceClassification.from_pretrained('bert-base-uncased', num_labels=2)

# Define training arguments (for older versions of Hugging Face)
training_args = TrainingArguments(
    output_dir='./results',          # output directory
    learning_rate=2e-5,              # Learning rate
    per_device_train_batch_size=2,   # Batch size for training
    per_device_eval_batch_size=4,   # Batch size for evaluation
    num_train_epochs=1,              # Number of epochs
    weight_decay=0.01,               # Strength of weight decay
    logging_dir='./logs',            # Directory for storing logs
    logging_steps=10,                # Log every 10 steps
    save_steps=100,                  # Save model every 100 steps
    save_total_limit=3,              # Keep only the last 3 saved checkpoints
    max_steps=1000,                  # Limit the total number of steps

    )

# Define the Trainer
trainer = Trainer(
    model=model, 
    args=training_args, 
    train_dataset=train_dataset, 
    eval_dataset=test_dataset,
    tokenizer=tokenizer,  # Pass the tokenizer
)

# Train the model
trainer.train()
# Evaluate the model
eval_results = trainer.evaluate()

print(f"Evaluation results: {eval_results}")
# Save the model and tokenizer
model.save_pretrained('./review_classifier_model')
tokenizer.save_pretrained('./review_classifier_model')

print("Model and tokenizer saved!")
