#include "common_interfaces_cpp/hal/classnet.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <sstream>
#include <stdexcept>

const std::string MODEL = "/resources/models/yolo26n.onnx";
const int SIZE = 640;

static const std::array<const char*, 80> classes = {
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket", "bottle",
    "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange",
    "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant", "bed",
    "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard", "cell phone", "microwave", "oven",
    "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush"
};


BoundingBox::BoundingBox(
    int identifier,
    const std::string& class_id_str,
    float score,
    float xmin,
    float ymin,
    float xmax,
    float ymax
)
    : id(identifier),
      class_id(class_id_str),
      score(score),
      xmin(xmin),
      ymin(ymin),
      xmax(xmax),
      ymax(ymax)
{
}

std::string BoundingBox::to_string() const
{
    std::ostringstream oss;
    oss << "[id:" << id
        << "\nclass:" << class_id
        << "\nscore:" << score
        << "\nxmin:" << xmin
        << "\nymin:" << ymin
        << "\nxmax:" << xmax
        << "\nymax:" << ymax
        << "\n]";
    return oss.str();
}

NeuralNetwork::NeuralNetwork()
{
    net = cv::dnn::readNetFromONNX(MODEL);

    if (net.empty()) {
        throw std::runtime_error("Failed to load neural network model");
    }
}

std::vector<BoundingBox> NeuralNetwork::detect(const cv::Mat& image)
{
    std::vector<BoundingBox> bounding_boxes;

    if (image.empty()) {
        return bounding_boxes;
    }

    // Letterbox to 640 x 640, matching the Python example.
    const double gain = std::min(double(SIZE) / image.cols, double(SIZE) / image.rows);
    // nearbyint uses ties-to-even rounding, as Python round() does.
    const int newWidth = int(std::nearbyint(image.cols * gain));
    const int newHeight = int(std::nearbyint(image.rows * gain));
    const int left = (SIZE - newWidth) / 2, top = (SIZE - newHeight) / 2;
    cv::Mat resized, padded;
    cv::resize(image, resized, cv::Size(newWidth, newHeight));
    cv::copyMakeBorder(resized, padded, top, SIZE - newHeight - top,
        left, SIZE - newWidth - left, cv::BORDER_CONSTANT, cv::Scalar(114, 114, 114));
    cv::Mat blob = cv::dnn::blobFromImage(padded, 1.0 / 255.0,
        cv::Size(), cv::Scalar(), true, false, CV_32F);

    std::lock_guard<std::mutex> lock(net_mutex_);

    net.setInput(blob);
    cv::Mat output = net.forward();

    // Model output is [1, detections, 6]: x1, y1, x2, y2, score, class
    if (output.empty() || output.dims != 3 || output.size[2] < 6) {
        return bounding_boxes;
    }

    for (int i = 0; i < output.size[1]; ++i) {
        const float* row = output.ptr<float>(0, i);
        if (row[4] < 0.35) continue;
        const int classId = int(row[5]);
        if (classId < 0 || classId >= int(classes.size()))
            throw std::runtime_error("Unexpected class ID in model output.");
        const float x1 = std::clamp(float((row[0] - left) / gain), 0.0f, float(image.cols));
        const float y1 = std::clamp(float((row[1] - top) / gain), 0.0f, float(image.rows));
        const float x2 = std::clamp(float((row[2] - left) / gain), 0.0f, float(image.cols));
        const float y2 = std::clamp(float((row[3] - top) / gain), 0.0f, float(image.rows));

        BoundingBox bounding_box(
            classId,
            classes[classId],
            row[4],
            int(std::nearbyint(x1)),
            int(std::nearbyint(y1)),
            int(std::nearbyint(x2)),
            int(std::nearbyint(y2))
        );
    
        bounding_boxes.push_back(bounding_box);
    }

    return bounding_boxes;
}

// Get bounding boxes function
std::vector<BoundingBox> NeuralNetwork::getBoundingBoxes(const cv::Mat& img)
{
    std::vector<BoundingBox> bounding_boxes;

    if (img.empty()) {
        return bounding_boxes;
    }

    std::vector<BoundingBox> detections = detect(img);

    return detections;
}