# GearLaunch POD Generator (Cloud-Based)

এই প্রজেক্টে আপনার লো-স্পেক ল্যাপটপে কোনো ভারী ML মডেল বা ইমেজ আপস্কেলার ইনস্টল করতে হবে না। সব **AI ডিজাইন জেনারেশন, ব্যাকগ্রাউন্ড রিমুভাল এবং 3600×4800 px (300 DPI)** প্রসেসিং **GitHub Actions** ফ্রি ক্লাউড সার্ভারে সম্পন্ন হবে এবং প্রিভিউ দেখা যাবে **GitHub Pages**-এ।

## ফোল্ডার কাঠামো

```text
gearlaunch-pod-generator/
├── .github/workflows/pod_generator.yml
├── output/.gitkeep
├── generate_pod.py
├── index.html
└── README.md
```

## সেটআপ নির্দেশিকা

### ১. GitHub-এ ফাইল আপলোড করুন
1. GitHub-এ একটি নতুন রিপোজিটরি তৈরি করুন (যেমন: `gearlaunch-pod-generator`)।
2. এই ফোল্ডারের সব ফাইল (`.github/workflows/pod_generator.yml` এবং `output/.gitkeep` সহ) রিপোজিটরির `main` ব্রাঞ্চে আপলোড/পুশ করুন।

### ২. Repository Secrets-এ `GEMINI_API_KEY` যাচাই করুন
1. রিপোজিটরির **Settings → Secrets and variables → Actions** এ যান।
2. **Repository secrets** সেকশনে `GEMINI_API_KEY` আছে কি না নিশ্চিত করুন। না থাকলে **New repository secret** ক্লিক করে:
   - **Name:** `GEMINI_API_KEY`
   - **Secret:** আপনার Google AI Studio Gemini API Key দিন এবং সেভ করুন।

### ৩. GitHub Pages চালু করুন
1. রিপোজিটরির **Settings → Pages** এ যান।
2. **Source** হিসেবে `Deploy from a branch` নির্বাচন করুন।
3. **Branch** হিসেবে `main` এবং ফোল্ডার হিসেবে `/ (root)` নির্বাচন করে **Save** করুন।
4. কিছুক্ষণের মধ্যে আপনার প্রিভিউ সাইটের লিংক তৈরি হবে।

### ৪. ডিজাইন জেনারেট করুন (Workflow চালান)
1. রিপোজিটরির **Actions** ট্যাবে যান।
2. **GearLaunch POD Generator** সিলেক্ট করুন।
3. **Run workflow** ক্লিক করে:
   - `design_idea`: আপনার টি-শার্ট ডিজাইন আইডিয়া লিখুন (ইংরেজিতে লিখলে ভালো ফল পাবেন)।
   - `shirt_tone`: `dark` অথবা `light` সিলেক্ট করুন।
4. **Run workflow** বাটনে ক্লিক করুন। কাজ শেষ হলে `output/latest.png` এবং একটি টাইমস্ট্যাম্পড PNG অটোমেটিক রিপোজিটরিতে সেভ হবে এবং GitHub Actions artifact (`gearlaunch-print-ready-png`) হিসেবেও ডাউনলোড করতে পারবেন।

> **নোট:** `generate_pod.py`-এ লেগ্যাসি `gemini-2.5-flash` ও `imagen-3.0-generate-002` মডেলের পরিবর্তে বর্তমান `gemini-helium` এবং `gemini-nano-banana-3` (`google-genai >= 3.8.0`, `v1beta`) ব্যবহার করা হয়েছে।
