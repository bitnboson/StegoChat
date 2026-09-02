# StegoChat

**Secure communication through image-based steganography**

StegoChat is a web-based chat application that allows users to exchange messages normally or hide encrypted messages inside images using steganography. Instead of transmitting secret text directly, messages are embedded within image data and can be extracted only by users who understand the encoding scheme.

The project demonstrates full-stack software engineering, client-server communication, image processing, bit-level data manipulation, and security-oriented system design. The underlying implementation was built using Flask, JavaScript, HTML, and CSS.

---

## Demo

### Normal Chat

```text
Alice → "Hello Bob"
```

### Steganographic Chat

```text
Alice
  ↓
Secret Message
  ↓
Encode into Image
  ↓
Transmit Image
  ↓
Bob Receives Image
  ↓
Extract Hidden Message
```

The transmitted image appears normal to observers while carrying hidden message data.

---

## Key Features

* Real-time web-based messaging
* Image-based steganography
* Hidden message extraction
* Client-server architecture
* Browser-based interface
* Bit-level image manipulation
* Flask backend services
* Lightweight deployment

---

## System Architecture

```text
┌─────────────┐
│   Sender    │
└──────┬──────┘
       │
       ▼
┌───────────────────┐
│ Message Encoder   │
│ (Steganography)   │
└──────┬────────────┘
       │
       ▼
┌───────────────────┐
│ Image Carrier     │
└──────┬────────────┘
       │
       ▼
┌───────────────────┐
│ Flask Backend     │
└──────┬────────────┘
       │
       ▼
┌───────────────────┐
│ Recipient Client  │
└──────┬────────────┘
       │
       ▼
┌───────────────────┐
│ Hidden Message    │
│ Extraction        │
└───────────────────┘
```

---

## Technical Challenges

### Image Steganography

The primary challenge was implementing message hiding through direct manipulation of image data. The application modifies image information at the bit level while preserving the visual appearance of the image. Similar techniques are commonly known as Least Significant Bit (LSB) steganography.

### Data Integrity

Hidden information must survive transmission without corrupting the image or destroying the embedded payload.

### Browser Performance

Bit-level operations are computationally intensive in browser environments and required careful implementation to maintain responsiveness. The original project notes this as one of the major engineering challenges encountered.

### Client–Server Communication

The messaging workflow required reliable coordination between the browser frontend and Flask backend.

---

## Tech Stack

### Backend

* Python
* Flask

### Frontend

* JavaScript
* HTML
* CSS

### Concepts

* Steganography
* Image Processing
* Secure Communication
* Web Development
* Client-Server Systems

---

## Repository Structure

```text
StegoChat/
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
├── templates/
│
├── app.py
│
└── README.md
```

---

## Engineering Highlights

This project demonstrates:

* Full-stack application development
* Security-oriented design thinking
* Custom data encoding algorithms
* Image processing techniques
* Web application architecture
* Debugging and deployment experience
* End-to-end product implementation

---

## What I Built

My primary contributions included:

* Designing the steganographic message embedding workflow
* Implementing image encoding and decoding logic
* Developing backend communication services
* Integrating frontend and backend components
* Testing message recovery and transmission reliability
* Troubleshooting deployment and runtime issues

---

## Why This Project Matters

Most chat applications focus on encryption. StegoChat explores an additional layer of privacy: concealing the existence of communication itself.

While intended as an educational and experimental project, it provided valuable experience in:

* Security engineering
* Information hiding techniques
* Full-stack development
* System design
* Software debugging

---

## Future Improvements

* End-to-end encryption
* Stronger steganographic algorithms
* File transfer support
* Group messaging
* Mobile-friendly interface
* Resistance against steganalysis techniques

---

## License

This project was created for educational and research purposes.
