# Build every FraudBuster image for both Apple Silicon (arm64) and Windows/Intel (amd64).
#
#   docker buildx create --name fraudbuster --use      # once per machine
#   docker login                                       # as gerald031313
#   docker buildx bake --push                          # build + push all images
#   docker buildx bake --push flask-app dashboard      # just some of them
#
# Works the same in macOS Terminal and Windows PowerShell.

variable "REGISTRY" { default = "gerald031313" }
variable "TAG" { default = "latest" }
# Where the BERT weights are copied from (see review-classifier/Dockerfile).
# After your first push, switch this to "gerald031313/review-classifier:latest".
variable "MODEL_IMAGE" { default = "caffeinatedkong/review-classifier:latest" }

group "default" {
  targets = ["flask-app", "review-classifier", "relevance-scorer", "scraper", "mongo-store", "scheduler", "dashboard"]
}

target "_common" {
  context   = "."
  platforms = ["linux/amd64", "linux/arm64"]
}

function "tags" {
  params = [name]
  result = ["${REGISTRY}/${name}:${TAG}"]
}

target "flask-app" {
  inherits   = ["_common"]
  dockerfile = "flask-app/Dockerfile"
  tags       = tags("flask-app")
}

target "review-classifier" {
  inherits   = ["_common"]
  dockerfile = "review-classifier/Dockerfile"
  args       = { MODEL_IMAGE = MODEL_IMAGE }
  tags       = tags("review-classifier")
}

target "relevance-scorer" {
  inherits   = ["_common"]
  dockerfile = "relevance-scorer/Dockerfile"
  tags       = tags("relevance-scorer")
}

target "scraper" {
  inherits   = ["_common"]
  dockerfile = "scraper/Dockerfile"
  tags       = tags("scraper")
}

target "mongo-store" {
  inherits   = ["_common"]
  dockerfile = "mongo-store/Dockerfile"
  tags       = tags("mongo-store")
}

target "scheduler" {
  inherits   = ["_common"]
  dockerfile = "scheduler/Dockerfile"
  tags       = tags("scheduler")
}

target "dashboard" {
  inherits = ["_common"]
  context  = "dashboard"
  tags     = tags("dashboard")
}
