import math

import torch
from torch import nn

# inheriting from nn.Module let's PyTorch track its trainable parameters
class Attention(nn.Module):
    # define the attention model layers (without specifying how data)
    # moves between the layers
    # hidden_size=16 sets the default internal representation size
    def __init__(self, hidden_size=16):
        super().__init__()

        # each nn.Linear(5, 16) learns to transform 5 input numbers
        # into 16 output numbers using weights and biases;
        # for example, suppose each token is represented by 5 numbers
        # these layers turn each token into a query, key and value, each containing 
        # 16 numbers
        # PyTorch initializes these with random values
        self.query = nn.Linear(5, hidden_size)
        self.key = nn.Linear(5, hidden_size)
        self.value = nn.Linear(5, hidden_size)

        # this transforms a 16-number representation into two class (raw) scores
        self.classifier = nn.Linear(hidden_size, 2)

    def forward(self, operations):
        """
        Process one file's sequence of operations
        Input: float32 tensor [N, 4] 
        Columns: is_write, offset, io_size, time_gap_ms
        Returns: two raw class scores and attention weights
        """
        # operations columns: is_write, offset, io_size, time_gap_ms
        # extract the read/write flags
        flags = operations[:, :1]
        # reduce the scale of large numbers
        # torch.log1p(x) calculates ln(1+x) for each number
        measurements = torch.log1p(operations[:, 1:])

        # add operation positions
        positions = torch.arange(
            len(operations),
            device=operations.device,
            dtype=operations.dtype,
        ).unsqueeze(1) # unsqueeze -> the result is a column 

        # join the feature columns
        # columns are:
        # is_write, log1p(offset), log1p(io_size), log1p(time_gap_ms)
        # log1p(position)

        features = torch.cat(
            [flags, measurements, torch.log1p(positions)],
            dim=1
        )

        # the query later uses its stored matrix and bias to calculate
        # queries = features @ self.query.weight.T + self.query.bias
        queries = self.query(features)
        keys = self.key(features)
        values = self.value(features)

        # each row contains scores against all operations within the same file
        # we use every entry (not only the diagonal ones)
        # those values are called scaled(because we divide by the square root of the query dimension) dot-product scores
        scores = queries @ keys.T / math.sqrt(queries.shape[1])
        # softmax converts each row of scores into nonnegative weights that sum to 1
        weights = torch.softmax(scores, dim=-1)

        # each row in weights corresponds to one operation acting as the query
        # so we basically produce one 16-number vector per queried operation by
        # combining the value vectors according to the corresponding row of
        # attention weights
        contextual_operations = weights @ values
        file_vector = contextual_operations.mean(dim=0)

        class_scores = self.classifier(file_vector)
        return class_scores, weights