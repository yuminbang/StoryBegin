export function calculateChangePercentage(original, current) {
    if (!original && !current) return 0;
    if (!original) return 100;
    if (!current) return 100;
    
    // Optimization: If lengths differ by more than threshold immediately
    // But we need exact percentage.
    // Let's assume max length 10000.
    
    const len1 = original.length;
    const len2 = current.length;
    const maxLen = Math.max(len1, len2);
    
    if (maxLen === 0) return 0;
    
    // If string is very long, Levenshtein is too slow.
    // Use a faster approximation: Token-based diff or just simple char diff?
    // Let's use Levenshtein with a cap? No, we need percentage.
    
    // For large text, standard Levenshtein is too slow (O(NM)).
    // 5000 * 5000 = 25,000,000. It might block UI.
    // Let's use a simpler metric: "Bag of words" (Jaccard Index) on characters?
    // Or just 3-grams?
    // Jaccard Index on 2-grams (bigrams) is a good proxy for edit distance.
    
    const distance = getLevenshteinDistance(original, current);
    return (distance / maxLen) * 100;
}

function getLevenshteinDistance(s1, s2) {
    // If too long, truncate or fallback?
    // Let's limit to first 2000 chars for perf if strictly necessary, 
    // but users might edit the end.
    // If length > 2000, switch to simple length diff? 
    // Or just allow it. Modern JS engines are fast.
    // Let's try to be smart: if abs(len1-len2) > threshold, we know it's > threshold.
    
    if (s1.length > 2000 || s2.length > 2000) {
        // Fallback to Jaccard-like or simpler check
        // Count matching characters at same index? No.
        // Let's just return length diff percentage as a lower bound? 
        // User asked for "threshold".
        // Let's just use 2000 char limit for expensive check.
        // Or optimize space to O(min(N,M)).
        return getEditDistance(s1, s2);
    }
    return getEditDistance(s1, s2);
}

function getEditDistance(a, b) {
    if (a.length === 0) return b.length; 
    if (b.length === 0) return a.length; 

    var matrix = [];

    // increment along the first column of each row
    var i;
    for (i = 0; i <= b.length; i++) {
        matrix[i] = [i];
    }

    // increment each column in the first row
    var j;
    for (j = 0; j <= a.length; j++) {
        matrix[0][j] = j;
    }

    // Fill in the rest of the matrix
    for (i = 1; i <= b.length; i++) {
        for (j = 1; j <= a.length; j++) {
            if (b.charAt(i - 1) == a.charAt(j - 1)) {
                matrix[i][j] = matrix[i - 1][j - 1];
            } else {
                matrix[i][j] = Math.min(
                    matrix[i - 1][j - 1] + 1, // substitution
                    Math.min(
                        matrix[i][j - 1] + 1, // insertion
                        matrix[i - 1][j] + 1  // deletion
                    )
                );
            }
        }
    }

    return matrix[b.length][a.length];
}
