if __name__ == '__main__':
    lines = ['from dotenv import load_dotenv', 'import os', '', '', 'load_dotenv()', '']
    
    with open('.env', 'r') as file:
        for line in file:
            out = line.strip().split('=')
            
            if len(out) == 2:
                key = out[0]
                lines.append(f"{key} = os.getenv(\"{key}\")")
            else:
                lines.append('')
    with open('src/auths.py', 'w') as file:
        for item in lines:
            file.write(str(item) + '\n')