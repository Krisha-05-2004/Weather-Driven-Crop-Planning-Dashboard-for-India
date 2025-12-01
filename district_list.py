import os
import pandas as pd

csv_folder = 'archive (1)/'
district_rows = []

for fname in os.listdir(csv_folder):
    if fname.endswith('.csv'):
        state = fname.replace('.csv', '').lower().replace(' ', '')
        df = pd.read_csv(os.path.join(csv_folder, fname))
        # Adjust as per column names present (see your screenshot)
        if 'DISTRICT NAME' in df.columns:
            districts = df['DISTRICT NAME'].unique()
        elif 'district' in df.columns:
            districts = df['district'].unique()
        else:
            continue
        for district in districts:
            # Clean up for API compatibility
            district_clean = str(district).split(',')[0].split('(')[0].strip().lower().replace(' ', '')
            district_rows.append({'state': state, 'district': district_clean})

# Save master list
df_out = pd.DataFrame(district_rows).drop_duplicates()
df_out.to_csv('districts_list.csv', index=False)
print('Created districts_list.csv with all state/district names.')
