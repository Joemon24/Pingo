variable "name_prefix" {
  description = "Non-secret resource name prefix. No credential values belong in Terraform inputs."
  type        = string
  default     = "pingo-dev"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,24}$", var.name_prefix))
    error_message = "Use 3-25 lowercase letters, digits or hyphens, beginning with a letter."
  }
}

variable "availability_zone" {
  description = "Optional standard Mumbai AZ. Null chooses the first available standard AZ at plan time."
  type        = string
  default     = null

  validation {
    condition     = var.availability_zone == null ? true : can(regex("^ap-south-1[a-z]$", var.availability_zone))
    error_message = "The availability zone must be a standard ap-south-1 zone."
  }
}

variable "swap_size_mib" {
  description = "Swap on the encrypted root disk. Swap adds headroom, not physical memory."
  type        = number
  default     = 2048

  validation {
    condition     = contains([1024, 2048], var.swap_size_mib)
    error_message = "Choose 1024 or 2048 MiB of swap."
  }
}
